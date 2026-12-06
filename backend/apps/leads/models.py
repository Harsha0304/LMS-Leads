from django.conf import settings
from django.db import models
from django.utils import timezone
from apps.common.models import ArchivableModel, UUIDTimeStampedModel
from apps.common.utils import normalize_email, normalize_phone


class Lead(UUIDTimeStampedModel, ArchivableModel):
    """Core tenant-isolated Lead entity."""

    STATUS_CHOICES = [
        ("new", "New"),
        ("in_progress", "In Progress"),
        ("qualified", "Qualified"),
        ("won", "Won"),
        ("lost", "Lost"),
    ]

    PRIORITY_CHOICES = [
        ("low", "Low"),
        ("medium", "Medium"),
        ("high", "High"),
        ("urgent", "Urgent"),
    ]

    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.CASCADE,
        related_name="leads",
    )
    project = models.ForeignKey(
        "projects.Project",
        on_delete=models.CASCADE,
        related_name="leads",
    )
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="owned_leads",
    )
    stage = models.ForeignKey(
        "pipeline.PipelineStage",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="leads",
    )
    lead_source = models.ForeignKey(
        "lead_sources.LeadSource",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="leads",
    )
    campaign = models.ForeignKey(
        "campaigns.Campaign",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="leads",
    )

    full_name = models.CharField(max_length=160)
    phone = models.CharField(max_length=40, blank=True, default="")
    normalized_phone = models.CharField(max_length=40, blank=True, default="", db_index=True)
    email = models.EmailField(blank=True, default="")
    normalized_email = models.EmailField(blank=True, default="", db_index=True)
    company = models.CharField(max_length=160, blank=True, default="")
    job_title = models.CharField(max_length=120, blank=True, default="")

    status = models.CharField(max_length=24, choices=STATUS_CHOICES, default="new", db_index=True)
    priority = models.CharField(max_length=16, choices=PRIORITY_CHOICES, default="medium", db_index=True)
    qualification_score = models.IntegerField(default=0)
    deal_value = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    custom_data = models.JSONField(default=dict, blank=True)
    notes = models.TextField(blank=True, default="")

    # Consent & Attribution
    consent_given = models.BooleanField(default=False)
    consent_timestamp = models.DateTimeField(null=True, blank=True)
    consent_text = models.TextField(blank=True, default="")
    utm_source = models.CharField(max_length=120, blank=True, default="")
    utm_medium = models.CharField(max_length=120, blank=True, default="")
    utm_campaign = models.CharField(max_length=120, blank=True, default="")
    utm_term = models.CharField(max_length=120, blank=True, default="")
    utm_content = models.CharField(max_length=120, blank=True, default="")

    # Duplicate tracking
    is_potential_duplicate = models.BooleanField(default=False)
    duplicate_of = models.ForeignKey(
        "self",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="potential_duplicates",
    )

    stage_entered_at = models.DateTimeField(default=timezone.now)
    first_response_at = models.DateTimeField(null=True, blank=True, db_index=True)
    last_activity_at = models.DateTimeField(null=True, blank=True, db_index=True)
    next_followup_at = models.DateTimeField(null=True, blank=True, db_index=True)
    won_at = models.DateTimeField(null=True, blank=True)
    lost_at = models.DateTimeField(null=True, blank=True)
    lost_reason = models.TextField(blank=True, default="")

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="created_leads",
    )

    class Meta:
        db_table = "leads_lead"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["organization", "project", "is_archived"]),
            models.Index(fields=["project", "status", "is_archived"]),
            models.Index(fields=["project", "owner", "is_archived"]),
            models.Index(fields=["project", "normalized_email"]),
            models.Index(fields=["project", "normalized_phone"]),
            models.Index(fields=["project", "is_archived", "last_activity_at"]),
            models.Index(fields=["created_at"]),
        ]

    def save(self, *args, **kwargs):
        self.normalized_email = normalize_email(self.email)
        self.normalized_phone = normalize_phone(self.phone)
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"{self.full_name} ({self.project.code})"


class CSVImportJob(UUIDTimeStampedModel):
    """Tracks multi-step CSV import preview, mapping, execution, and error reporting."""

    STATUS_CHOICES = [
        ("previewed", "Previewed"),
        ("processing", "Processing"),
        ("completed", "Completed"),
        ("failed", "Failed"),
    ]

    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.CASCADE,
        related_name="csv_import_jobs",
    )
    project = models.ForeignKey(
        "projects.Project",
        on_delete=models.CASCADE,
        related_name="csv_import_jobs",
    )
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        on_delete=models.SET_NULL,
        related_name="csv_import_jobs",
    )
    file_name = models.CharField(max_length=255)
    raw_csv_text = models.TextField()
    headers = models.JSONField(default=list)
    column_mapping = models.JSONField(default=dict)
    status = models.CharField(max_length=24, choices=STATUS_CHOICES, default="previewed")
    total_rows = models.PositiveIntegerField(default=0)
    created_count = models.PositiveIntegerField(default=0)
    duplicate_count = models.PositiveIntegerField(default=0)
    failed_count = models.PositiveIntegerField(default=0)
    failed_rows = models.JSONField(default=list)

    class Meta:
        db_table = "leads_csv_import_job"
        ordering = ["-created_at"]
