import uuid
from django.conf import settings
from django.db import models
from django.utils import timezone


class TimeStampedModel(models.Model):
    """Abstract base model providing created and updated timestamps."""

    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class UUIDTimeStampedModel(TimeStampedModel):
    """Abstract base model with UUID primary key and timestamps."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    class Meta:
        abstract = True


class ArchivableModel(models.Model):
    """Abstract mixin for archiving records instead of hard-deleting them."""

    is_archived = models.BooleanField(default=False, db_index=True)
    archived_at = models.DateTimeField(null=True, blank=True)
    archived_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )

    class Meta:
        abstract = True

    def archive(self, user=None) -> None:
        self.is_archived = True
        self.archived_at = timezone.now()
        self.archived_by = user
        self.save(update_fields=["is_archived", "archived_at", "archived_by", "updated_at"])

    def restore(self) -> None:
        self.is_archived = False
        self.archived_at = None
        self.archived_by = None
        self.save(update_fields=["is_archived", "archived_at", "archived_by", "updated_at"])


class SavedView(UUIDTimeStampedModel):
    """Per-user / per-project saved filter & column presets for enterprise workflows."""

    MODULE_CHOICES = [
        ("leads", "Leads"),
        ("followups", "Follow-ups"),
        ("campaigns", "Campaigns"),
        ("intelligence", "Sales Intelligence"),
    ]

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="saved_views")
    organization = models.ForeignKey("organizations.Organization", on_delete=models.CASCADE, related_name="+")
    project = models.ForeignKey("projects.Project", null=True, blank=True, on_delete=models.CASCADE, related_name="+")
    module = models.CharField(max_length=32, choices=MODULE_CHOICES, default="leads", db_index=True)
    name = models.CharField(max_length=100)
    filters = models.JSONField(default=dict, blank=True)
    is_default = models.BooleanField(default=False)

    class Meta:
        db_table = "common_saved_view"
        ordering = ["-is_default", "name"]
        indexes = [
            models.Index(fields=["user", "module", "project"]),
        ]
