from django.db import models
from apps.common.models import UUIDTimeStampedModel


class Permission(UUIDTimeStampedModel):
    """Granular capability permission code."""

    code = models.CharField(max_length=100, unique=True, db_index=True)
    name = models.CharField(max_length=150)
    module = models.CharField(max_length=60, db_index=True)

    class Meta:
        db_table = "roles_permissions_permission"
        ordering = ["module", "code"]

    def __str__(self) -> str:
        return self.code


class Role(UUIDTimeStampedModel):
    """RBAC Role assigned at platform, organization, or project scope."""

    SCOPE_CHOICES = [
        ("platform", "Platform"),
        ("organization", "Organization"),
        ("project", "Project"),
    ]

    code = models.CharField(max_length=64, unique=True, db_index=True)
    name = models.CharField(max_length=120)
    scope = models.CharField(max_length=32, choices=SCOPE_CHOICES, default="project")
    description = models.TextField(blank=True, default="")
    is_system = models.BooleanField(default=True)
    permissions = models.ManyToManyField(Permission, related_name="roles", blank=True)

    class Meta:
        db_table = "roles_permissions_role"
        ordering = ["name"]

    def __str__(self) -> str:
        return f"{self.name} ({self.code})"
