from django.conf import settings
from django.db import models
from apps.common.models import UUIDTimeStampedModel


class AssignmentHistory(UUIDTimeStampedModel):
    """Tracks every lead ownership assignment and reassignment."""

    TYPE_CHOICES = [
        ("manual", "Manual"),
        ("round_robin", "Round Robin"),
        ("auto_default", "Auto Default"),
        ("reassigned", "Reassigned"),
        ("unassigned", "Unassigned"),
    ]

    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.CASCADE,
        related_name="assignment_history",
    )
    project = models.ForeignKey(
        "projects.Project",
        on_delete=models.CASCADE,
        related_name="assignment_history",
    )
    lead = models.ForeignKey(
        "leads.Lead",
        on_delete=models.CASCADE,
        related_name="assignment_history",
    )
    previous_owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )
    new_owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )
    assigned_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )
    assignment_type = models.CharField(max_length=24, choices=TYPE_CHOICES, default="manual")
    reason = models.TextField(blank=True, default="")

    class Meta:
        db_table = "assignment_history"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["lead", "created_at"]),
        ]
