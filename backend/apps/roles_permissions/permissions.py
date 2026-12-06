from django.db.models import Q
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import BasePermission
from apps.memberships.models import OrganizationMembership, ProjectMembership
from apps.organizations.models import Organization
from apps.projects.models import Project
from .constants import ALL_PERMISSION_CODES, ROLE_ORGANIZATION_ADMIN


def is_platform_admin(user) -> bool:
    if not user or not user.is_authenticated or not user.is_active:
        return False
    return bool(user.is_platform_admin or user.is_superuser)


def get_org_membership(user, organization) -> OrganizationMembership | None:
    if not user or not user.is_authenticated or not user.is_active:
        return None
    org_id = organization.id if isinstance(organization, Organization) else organization
    return (
        OrganizationMembership.objects.select_related("role", "organization")
        .filter(user=user, organization_id=org_id, is_active=True)
        .first()
    )


def get_project_membership(user, project) -> ProjectMembership | None:
    if not user or not user.is_authenticated or not user.is_active:
        return None
    project_id = project.id if isinstance(project, Project) else project
    return (
        ProjectMembership.objects.select_related("role", "project", "project__organization")
        .filter(user=user, project_id=project_id, is_active=True)
        .first()
    )


def get_effective_permissions(user, organization=None, project=None) -> set[str]:
    """Resolve effective permission codes for user within an organization/project context."""
    if not user or not user.is_authenticated or not user.is_active:
        return set()
    if is_platform_admin(user):
        return set(ALL_PERMISSION_CODES)

    if project is not None and organization is None:
        organization = project.organization

    org_mem = get_org_membership(user, organization) if organization else None
    if organization is not None and org_mem is None:
        return set()

    if org_mem and org_mem.role.code == ROLE_ORGANIZATION_ADMIN:
        return set(org_mem.role.permissions.values_list("code", flat=True))

    if project is not None:
        proj_mem = get_project_membership(user, project)
        if proj_mem is None:
            return set()
        return set(proj_mem.role.permissions.values_list("code", flat=True))

    if org_mem:
        return set(org_mem.role.permissions.values_list("code", flat=True))

    return set()


def user_has_permission(user, permission_code: str, organization=None, project=None) -> bool:
    return permission_code in get_effective_permissions(user, organization=organization, project=project)


def require_org_permission(user, organization: Organization, permission_code: str) -> None:
    if not user_has_permission(user, permission_code, organization=organization):
        raise PermissionDenied("You do not have permission to perform this action in this organization.")


def require_project_permission(user, project: Project, permission_code: str) -> None:
    if not user_has_permission(user, permission_code, organization=project.organization, project=project):
        raise PermissionDenied("You do not have permission to perform this action in this project.")


def can_view_all_project_leads(user, project: Project) -> bool:
    perms = get_effective_permissions(user, organization=project.organization, project=project)
    return "lead.view_all" in perms or "lead.view_team" in perms


def get_accessible_organizations(user):
    if not user or not user.is_authenticated or not user.is_active:
        return Organization.objects.none()
    if is_platform_admin(user):
        return Organization.objects.all()
    return Organization.objects.filter(
        memberships__user=user,
        memberships__is_active=True,
    ).distinct()


def get_accessible_projects(user, organization_id=None):
    if not user or not user.is_authenticated or not user.is_active:
        return Project.objects.none()
    qs = Project.objects.select_related("organization")
    if organization_id:
        qs = qs.filter(organization_id=organization_id)
    if is_platform_admin(user):
        return qs
    return qs.filter(
        Q(
            organization__memberships__user=user,
            organization__memberships__is_active=True,
            organization__memberships__role__code=ROLE_ORGANIZATION_ADMIN,
        )
        | Q(
            organization__memberships__user=user,
            organization__memberships__is_active=True,
            memberships__user=user,
            memberships__is_active=True,
        )
    ).distinct()


class IsPlatformAdmin(BasePermission):
    def has_permission(self, request, view):
        return is_platform_admin(request.user)
