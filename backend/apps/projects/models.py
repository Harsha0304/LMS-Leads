import secrets
from django.conf import settings as django_settings
from django.db import models
from django.utils.text import slugify
from apps.common.models import UUIDTimeStampedModel


def generate_public_key() -> str:
    return f"prj_{secrets.token_urlsafe(18)}"


def default_project_settings() -> dict:
    return {
        "duplicate_check_fields": ["email", "phone"],
        "auto_score_on_create": True,
        "default_priority": "medium",
    }


def default_lead_capture_settings() -> dict:
    return {
        "enabled": True,
        "require_consent": True,
        "consent_text": "I agree to be contacted regarding this inquiry.",
        "auto_create_followup": True,
        "first_followup_hours": 4,
        "required_fields": ["full_name", "phone"],
        "honeypot_field": "website_hp",
    }


class Project(UUIDTimeStampedModel):
    """Configurable project workspace isolated within an organization."""

    ASSIGNMENT_MANUAL = "manual"
    ASSIGNMENT_ROUND_ROBIN = "round_robin"
    ASSIGNMENT_AUTO_DEFAULT = "auto_default"
    ASSIGNMENT_MODES = [
        (ASSIGNMENT_MANUAL, "Manual"),
        (ASSIGNMENT_ROUND_ROBIN, "Round Robin"),
        (ASSIGNMENT_AUTO_DEFAULT, "Auto Default Owner"),
    ]

    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.CASCADE,
        related_name="projects",
    )
    name = models.CharField(max_length=150)
    slug = models.SlugField(max_length=160)
    code = models.CharField(max_length=32)
    description = models.TextField(blank=True, default="")
    public_key = models.CharField(max_length=64, unique=True, default=generate_public_key, db_index=True)
    is_active = models.BooleanField(default=True, db_index=True)
    assignment_mode = models.CharField(max_length=32, choices=ASSIGNMENT_MODES, default=ASSIGNMENT_MANUAL)
    default_assignee = models.ForeignKey(
        django_settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="default_assigned_projects",
    )
    last_round_robin_user = models.ForeignKey(
        django_settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )
    settings = models.JSONField(default=default_project_settings)
    lead_capture_settings = models.JSONField(default=default_lead_capture_settings)
    created_by = models.ForeignKey(
        django_settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="created_projects",
    )

    class Meta:
        db_table = "projects_project"
        unique_together = [("organization", "slug"), ("organization", "code")]
        ordering = ["name"]
        indexes = [
            models.Index(fields=["organization", "is_active"]),
        ]

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        if self.code:
            self.code = self.code.upper().strip()
        if not self.public_key:
            self.public_key = generate_public_key()
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"{self.organization.code} / {self.name}"
