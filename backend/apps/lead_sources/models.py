from django.db import models
from apps.common.models import UUIDTimeStampedModel


class LeadSource(UUIDTimeStampedModel):
    """Configurable lead acquisition source per project."""

    CHANNEL_CHOICES = [
        ("website", "Website"),
        ("meta_ads", "Meta Lead Ads"),
        ("google_ads", "Google Ads"),
        ("whatsapp", "WhatsApp"),
        ("email", "Email"),
        ("referral", "Referral"),
        ("csv_import", "CSV Import"),
        ("direct", "Direct / Manual"),
        ("api", "External API"),
    ]

    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.CASCADE,
        related_name="lead_sources",
    )
    project = models.ForeignKey(
        "projects.Project",
        on_delete=models.CASCADE,
        related_name="lead_sources",
    )
    name = models.CharField(max_length=100)
    code = models.CharField(max_length=50)
    channel = models.CharField(max_length=32, choices=CHANNEL_CHOICES, default="direct")
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "lead_sources_lead_source"
        unique_together = [("project", "code")]
        ordering = ["name"]

    def __str__(self) -> str:
        return f"{self.name} ({self.project.code})"
