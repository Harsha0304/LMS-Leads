from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated

from apps.memberships.models import OrganizationMembership, ProjectMembership
from apps.roles_permissions.permissions import is_platform_admin
from .models import AuditLog
from .serializers import AuditLogSerializer


class AuditLogViewSet(viewsets.ReadOnlyModelViewSet):
    """Read-only tenant-isolated audit trail."""

    serializer_class = AuditLogSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["organization", "project", "action", "entity_type", "actor"]
    search_fields = ["action", "entity_type", "entity_id", "actor__email"]
    ordering_fields = ["created_at"]

    def get_queryset(self):
        user = self.request.user
        qs = AuditLog.objects.select_related("actor", "organization", "project")
        if is_platform_admin(user):
            return qs

        permitted_orgs = OrganizationMembership.objects.filter(
            user=user, is_active=True, role__permissions__code="audit.view"
        ).values_list("organization_id", flat=True)
        permitted_projects = ProjectMembership.objects.filter(
            user=user, is_active=True, role__permissions__code="audit.view"
        ).values_list("project_id", flat=True)

        return qs.filter(
            organization_id__in=permitted_orgs
        ) | qs.filter(
            project_id__in=permitted_projects
        )
