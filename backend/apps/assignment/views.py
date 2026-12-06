from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated

from apps.roles_permissions.permissions import get_accessible_projects
from .models import AssignmentHistory
from .serializers import AssignmentHistorySerializer


class AssignmentHistoryViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = AssignmentHistorySerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["lead", "project"]

    def get_queryset(self):
        projects = get_accessible_projects(self.request.user)
        return AssignmentHistory.objects.select_related("previous_owner", "new_owner", "assigned_by").filter(
            project__in=projects
        )
