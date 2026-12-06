from django.conf import settings
from django.db import models
from django.utils import timezone
from apps.common.models import UUIDTimeStampedModel


class Activity(UUIDTimeStampedModel):
    """Chronological sales and engagement activity logged against a lead."""

    TYPE_CHOICES = [
        ("call", "Phone Call"),
        ("meeting", "Meeting"),
        ("note", "Note"),
        ("email", "Email"),
        ("task", "Task"),
        ("other", "Other"),
    ]

    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.CASCADE,
        related_name="activities",
    )
    project = models.ForeignKey(
        "projects.Project",
        on_delete=models.CASCADE,
        related_name="activities",
    )
    lead = models.ForeignKey(
        "leads.Lead",
        on_delete=models.CASCADE,
        related_name="activities",
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="activities",
    )
    activity_type = models.CharField(max_length=24, choices=TYPE_CHOICES, default="note", db_index=True)
    subject = models.CharField(max_length=200)
    description = models.TextField(blank=True, default="")
    outcome = models.CharField(max_length=150, blank=True, default="")
    duration_minutes = models.PositiveIntegerField(null=True, blank=True)
    occurred_at = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        db_table = "activities_activity"
        ordering = ["-occurred_at", "-created_at"]
        indexes = [
            models.Index(fields=["lead", "occurred_at"]),
            models.Index(fields=["project", "occurred_at"]),
        ]
