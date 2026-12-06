from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated

from apps.roles_permissions.permissions import get_accessible_projects, require_project_permission
from .models import LeadScoringRule
from .serializers import LeadScoringRuleSerializer


class LeadScoringRuleViewSet(viewsets.ModelViewSet):
    serializer_class = LeadScoringRuleSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["project", "is_active"]

    def get_queryset(self):
        projects = get_accessible_projects(self.request.user)
        return LeadScoringRule.objects.filter(project__in=projects)

    def perform_create(self, serializer):
        project = serializer.validated_data["project"]
        require_project_permission(self.request.user, project, "project.configure")
        serializer.save(organization=project.organization)

    def perform_update(self, serializer):
        instance = self.get_object()
        require_project_permission(self.request.user, instance.project, "project.configure")
        serializer.save()
