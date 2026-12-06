from django.db import models
from apps.common.models import UUIDTimeStampedModel


class Campaign(UUIDTimeStampedModel):
    """Marketing campaign scoped to a project and organization."""

    STATUS_CHOICES = [
        ("draft", "Draft"),
        ("active", "Active"),
        ("paused", "Paused"),
        ("completed", "Completed"),
    ]

    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.CASCADE,
        related_name="campaigns",
    )
    project = models.ForeignKey(
        "projects.Project",
        on_delete=models.CASCADE,
        related_name="campaigns",
    )
    lead_source = models.ForeignKey(
        "lead_sources.LeadSource",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="campaigns",
    )
    name = models.CharField(max_length=150)
    code = models.CharField(max_length=64)
    channel = models.CharField(max_length=64, default="digital")
    budget = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    spend = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    start_date = models.DateField(null=True, blank=True)
    end_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=24, choices=STATUS_CHOICES, default="active", db_index=True)
    utm_source = models.CharField(max_length=100, blank=True, default="")
    utm_medium = models.CharField(max_length=100, blank=True, default="")
    utm_campaign = models.CharField(max_length=100, blank=True, default="")
    description = models.TextField(blank=True, default="")

    class Meta:
        db_table = "campaigns_campaign"
        unique_together = [("project", "code")]
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["project", "status"]),
        ]

    def __str__(self) -> str:
        return f"{self.name} ({self.project.code})"


class CampaignMetric(UUIDTimeStampedModel):
    """Daily or periodic performance snapshot for a campaign."""

    campaign = models.ForeignKey(Campaign, on_delete=models.CASCADE, related_name="metrics")
    metric_date = models.DateField(db_index=True)
    impressions = models.PositiveIntegerField(default=0)
    clicks = models.PositiveIntegerField(default=0)
    leads_count = models.PositiveIntegerField(default=0)
    converted_count = models.PositiveIntegerField(default=0)
    spend = models.DecimalField(max_digits=12, decimal_places=2, default=0)

    class Meta:
        db_table = "campaigns_metric"
        unique_together = [("campaign", "metric_date")]
        ordering = ["-metric_date"]
