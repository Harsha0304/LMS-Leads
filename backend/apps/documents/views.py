from django.http import FileResponse
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated

from apps.roles_permissions.permissions import (
    can_view_all_project_leads,
    get_accessible_projects,
    require_project_permission,
)
from .models import Document
from .serializers import DocumentSerializer


class DocumentViewSet(viewsets.ModelViewSet):
    serializer_class = DocumentSerializer
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]
    filterset_fields = ["lead", "project"]

    def get_queryset(self):
        projects = get_accessible_projects(self.request.user)
        return Document.objects.select_related("uploaded_by", "lead").filter(project__in=projects)

    def perform_create(self, serializer):
        lead = serializer.validated_data["lead"]
        if not get_accessible_projects(self.request.user).filter(id=lead.project_id).exists():
            raise PermissionDenied("Lead is outside your permitted projects.")
        require_project_permission(self.request.user, lead.project, "lead.update")
        if not can_view_all_project_leads(self.request.user, lead.project) and lead.owner_id != self.request.user.id:
            raise PermissionDenied("You can only upload documents to leads assigned to you.")
        uploaded_file = serializer.validated_data["file"]
        serializer.save(
            organization=lead.organization,
            project=lead.project,
            uploaded_by=self.request.user,
            original_filename=uploaded_file.name,
            content_type=getattr(uploaded_file, "content_type", "") or "",
            file_size=uploaded_file.size,
        )

    @action(detail=True, methods=["get"])
    def download(self, request, pk=None):
        doc = self.get_object()
        if not can_view_all_project_leads(request.user, doc.project) and doc.lead.owner_id != request.user.id:
            raise PermissionDenied("You do not have access to this lead's documents.")
        return FileResponse(doc.file.open("rb"), as_attachment=True, filename=doc.original_filename)
