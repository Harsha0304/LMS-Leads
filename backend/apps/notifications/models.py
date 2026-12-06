from django.conf import settings
from django.db import models
from apps.common.models import UUIDTimeStampedModel


class Notification(UUIDTimeStampedModel):
    """In-app notification for assignments, reminders, and system alerts."""

    TYPE_CHOICES = [
        ("lead_assigned", "Lead Assigned"),
        ("lead_reassigned", "Lead Reassigned"),
        ("followup_reminder", "Follow-up Reminder"),
        ("followup_overdue", "Follow-up Overdue"),
        ("system", "System Notification"),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications",
    )
    organization = models.ForeignKey(
        "organizations.Organization",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="notifications",
    )
    project = models.ForeignKey(
        "projects.Project",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="notifications",
    )
    notification_type = models.CharField(max_length=32, choices=TYPE_CHOICES, db_index=True)
    title = models.CharField(max_length=200)
    message = models.TextField()
    entity_type = models.CharField(max_length=64, blank=True, default="")
    entity_id = models.CharField(max_length=100, blank=True, default="")
    is_read = models.BooleanField(default=False, db_index=True)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "notifications_notification"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["user", "is_read", "created_at"]),
        ]
