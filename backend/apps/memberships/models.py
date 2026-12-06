from django.conf import settings
from django.db import models
from apps.common.models import UUIDTimeStampedModel


class OrganizationMembership(UUIDTimeStampedModel):
    """Links a user to an organization with an organization-level role."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="organization_memberships",
    )
    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.CASCADE,
        related_name="memberships",
    )
    role = models.ForeignKey(
        "roles_permissions.Role",
        on_delete=models.PROTECT,
        related_name="organization_memberships",
    )
    is_active = models.BooleanField(default=True, db_index=True)
    invited_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )

    class Meta:
        db_table = "memberships_organization_membership"
        unique_together = [("user", "organization")]
        indexes = [
            models.Index(fields=["organization", "user", "is_active"]),
        ]

    def __str__(self) -> str:
        return f"{self.user.email} @ {self.organization.code} ({self.role.code})"


class ProjectMembership(UUIDTimeStampedModel):
    """Links an organization member to a specific project with a project-level role."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="project_memberships",
    )
    project = models.ForeignKey(
        "projects.Project",
        on_delete=models.CASCADE,
        related_name="memberships",
    )
    role = models.ForeignKey(
        "roles_permissions.Role",
        on_delete=models.PROTECT,
        related_name="project_memberships",
    )
    is_active = models.BooleanField(default=True, db_index=True)
    is_available_for_assignment = models.BooleanField(default=True)
    last_accessed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "memberships_project_membership"
        unique_together = [("user", "project")]
        indexes = [
            models.Index(fields=["project", "user", "is_active"]),
        ]

    def __str__(self) -> str:
        return f"{self.user.email} @ {self.project.code} ({self.role.code})"
