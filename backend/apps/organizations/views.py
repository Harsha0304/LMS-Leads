from django.db.models import Count
from rest_framework import viewsets
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated

from apps.audit_logs.services import record_audit_log
from apps.memberships.models import OrganizationMembership
from apps.roles_permissions.constants import ROLE_ORGANIZATION_ADMIN
from apps.roles_permissions.models import Role
from apps.roles_permissions.permissions import (
    get_accessible_organizations,
    is_platform_admin,
    require_org_permission,
)
from .serializers import OrganizationSerializer


class OrganizationViewSet(viewsets.ModelViewSet):
    """CRUD for Organizations with strict multi-tenant RBAC."""

    serializer_class = OrganizationSerializer
    permission_classes = [IsAuthenticated]
    search_fields = ["name", "code", "domain", "industry"]
    ordering_fields = ["name", "created_at"]

    def get_queryset(self):
        return (
            get_accessible_organizations(self.request.user)
            .annotate(
                project_count=Count("projects", distinct=True),
                member_count=Count("memberships", distinct=True),
            )
            .order_by("name")
        )

    def perform_create(self, serializer):
        if not is_platform_admin(self.request.user):
            # Allow authenticated platform admins, or if self-service is restricted:
            # Per RBAC: Platform Super Admin manages organizations.
            raise PermissionDenied("Only a Platform Super Admin can create organizations.")

        org = serializer.save(created_by=self.request.user)
        org_admin_role = Role.objects.filter(code=ROLE_ORGANIZATION_ADMIN).first()
        if org_admin_role:
            OrganizationMembership.objects.get_or_create(
                user=self.request.user,
                organization=org,
                defaults={"role": org_admin_role, "invited_by": self.request.user},
            )
        record_audit_log(
            actor=self.request.user,
            organization=org,
            action="organization.created",
            entity_type="Organization",
            entity_id=str(org.id),
            request=self.request,
            metadata={"name": org.name, "code": org.code},
        )

    def perform_update(self, serializer):
        org = self.get_object()
        require_org_permission(self.request.user, org, "org.manage")
        updated = serializer.save()
        record_audit_log(
            actor=self.request.user,
            organization=updated,
            action="organization.updated",
            entity_type="Organization",
            entity_id=str(updated.id),
            request=self.request,
        )

    def perform_destroy(self, instance):
        if not is_platform_admin(self.request.user):
            raise PermissionDenied("Only a Platform Super Admin can delete organizations.")
        instance.is_active = False
        instance.save(update_fields=["is_active", "updated_at"])
        record_audit_log(
            actor=self.request.user,
            organization=instance,
            action="organization.deactivated",
            entity_type="Organization",
            entity_id=str(instance.id),
            request=self.request,
        )
