from django.conf import settings
from django.db import models
from django.utils import timezone
from apps.common.models import UUIDTimeStampedModel


class FollowUpTask(UUIDTimeStampedModel):
    """Scheduled follow-up task with reminders, overdue tracking, and completion outcomes."""

    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("overdue", "Overdue"),
        ("completed", "Completed"),
        ("cancelled", "Cancelled"),
    ]

    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.CASCADE,
        related_name="followups",
    )
    project = models.ForeignKey(
        "projects.Project",
        on_delete=models.CASCADE,
        related_name="followups",
    )
    lead = models.ForeignKey(
        "leads.Lead",
        on_delete=models.CASCADE,
        related_name="followups",
    )
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="assigned_followups",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="created_followups",
    )
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True, default="")
    due_at = models.DateTimeField(db_index=True)
    reminder_at = models.DateTimeField(null=True, blank=True, db_index=True)
    reminder_sent = models.BooleanField(default=False)
    overdue_notified = models.BooleanField(default=False)
    status = models.CharField(max_length=24, choices=STATUS_CHOICES, default="pending", db_index=True)
    outcome = models.TextField(blank=True, default="")
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "followups_task"
        ordering = ["due_at"]
        indexes = [
            models.Index(fields=["project", "status", "due_at"]),
            models.Index(fields=["assigned_to", "status", "due_at"]),
        ]

    @property
    def is_overdue(self) -> bool:
        return self.status in ("pending", "overdue") and self.due_at < timezone.now()
