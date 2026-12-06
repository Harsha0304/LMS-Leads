from rest_framework import viewsets
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated

from apps.audit_logs.services import record_audit_log
from apps.roles_permissions.constants import ROLE_PLATFORM_SUPER_ADMIN
from apps.roles_permissions.permissions import (
    get_accessible_organizations,
    get_accessible_projects,
    is_platform_admin,
    require_org_permission,
    require_project_permission,
)
from .models import OrganizationMembership, ProjectMembership
from .serializers import OrganizationMembershipSerializer, ProjectMembershipSerializer


class OrganizationMembershipViewSet(viewsets.ModelViewSet):
    """Manage organization user memberships and organization-level roles."""

    serializer_class = OrganizationMembershipSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["organization", "user", "is_active"]

    def get_queryset(self):
        orgs = get_accessible_organizations(self.request.user)
        return (
            OrganizationMembership.objects.select_related("user", "organization", "role")
            .filter(organization__in=orgs)
            .order_by("user__full_name")
        )

    def perform_create(self, serializer):
        org = serializer.validated_data["organization"]
        role = serializer.validated_data["role"]
        require_org_permission(self.request.user, org, "user.manage")
        if role.code == ROLE_PLATFORM_SUPER_ADMIN and not is_platform_admin(self.request.user):
            raise PermissionDenied("Cannot assign platform_super_admin role.")
        membership = serializer.save(invited_by=self.request.user)
        record_audit_log(
            actor=self.request.user,
            organization=org,
            action="membership.org_created",
            entity_type="OrganizationMembership",
            entity_id=str(membership.id),
            request=self.request,
            metadata={"user_id": str(membership.user_id), "role": role.code},
        )

    def perform_update(self, serializer):
        instance = self.get_object()
        require_org_permission(self.request.user, instance.organization, "user.manage")
        new_role = serializer.validated_data.get("role", instance.role)
        if new_role.code == ROLE_PLATFORM_SUPER_ADMIN and not is_platform_admin(self.request.user):
            raise PermissionDenied("Cannot assign platform_super_admin role.")
        membership = serializer.save()
        record_audit_log(
            actor=self.request.user,
            organization=instance.organization,
            action="membership.org_updated",
            entity_type="OrganizationMembership",
            entity_id=str(membership.id),
            request=self.request,
            metadata={"role": membership.role.code, "is_active": membership.is_active},
        )


class ProjectMembershipViewSet(viewsets.ModelViewSet):
    """Manage project members, roles, and assignment availability."""

    serializer_class = ProjectMembershipSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["project", "user", "is_active", "is_available_for_assignment"]

    def get_queryset(self):
        projects = get_accessible_projects(self.request.user)
        return (
            ProjectMembership.objects.select_related("user", "project", "project__organization", "role")
            .filter(project__in=projects)
            .order_by("user__full_name")
        )

    def perform_create(self, serializer):
        project = serializer.validated_data["project"]
        target_user = serializer.validated_data["user"]
        role = serializer.validated_data["role"]
        require_project_permission(self.request.user, project, "user.manage")
        if role.code == ROLE_PLATFORM_SUPER_ADMIN and not is_platform_admin(self.request.user):
            raise PermissionDenied("Cannot assign platform_super_admin role.")
        # Enforce that user belongs to the project's organization
        if not OrganizationMembership.objects.filter(
            user=target_user, organization=project.organization, is_active=True
        ).exists():
            raise ValidationError({"user": "User must be an active member of the project's organization first."})
        membership = serializer.save()
        record_audit_log(
            actor=self.request.user,
            organization=project.organization,
            project=project,
            action="membership.project_created",
            entity_type="ProjectMembership",
            entity_id=str(membership.id),
            request=self.request,
            metadata={"user_id": str(target_user.id), "role": role.code},
        )

    def perform_update(self, serializer):
        instance = self.get_object()
        require_project_permission(self.request.user, instance.project, "user.manage")
        membership = serializer.save()
        record_audit_log(
            actor=self.request.user,
            organization=instance.project.organization,
            project=instance.project,
            action="membership.project_updated",
            entity_type="ProjectMembership",
            entity_id=str(membership.id),
            request=self.request,
            metadata={"role": membership.role.code, "is_active": membership.is_active},
        )
