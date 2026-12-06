from django.conf import settings
from django.db import models
from apps.common.models import UUIDTimeStampedModel


class PipelineStage(UUIDTimeStampedModel):
    """Project-configurable Kanban pipeline stage."""

    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.CASCADE,
        related_name="pipeline_stages",
    )
    project = models.ForeignKey(
        "projects.Project",
        on_delete=models.CASCADE,
        related_name="pipeline_stages",
    )
    name = models.CharField(max_length=80)
    code = models.CharField(max_length=60)
    color = models.CharField(max_length=20, default="#1677ff")
    order = models.PositiveIntegerField(default=0)
    win_probability = models.PositiveIntegerField(default=20)
    is_default = models.BooleanField(default=False)
    is_won = models.BooleanField(default=False)
    is_lost = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    allowed_next_stage_codes = models.JSONField(default=list, blank=True)

    class Meta:
        db_table = "pipeline_stage"
        unique_together = [("project", "code")]
        ordering = ["order", "name"]
        indexes = [
            models.Index(fields=["project", "order", "is_active"]),
        ]

    def __str__(self) -> str:
        return f"{self.project.code}: {self.name}"


class LeadStageHistory(UUIDTimeStampedModel):
    """Complete audit history of every pipeline stage transition."""

    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.CASCADE,
        related_name="stage_history",
    )
    project = models.ForeignKey(
        "projects.Project",
        on_delete=models.CASCADE,
        related_name="stage_history",
    )
    lead = models.ForeignKey(
        "leads.Lead",
        on_delete=models.CASCADE,
        related_name="stage_history",
    )
    from_stage = models.ForeignKey(
        PipelineStage,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )
    to_stage = models.ForeignKey(
        PipelineStage,
        on_delete=models.PROTECT,
        related_name="+",
    )
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="stage_changes",
    )
    note = models.TextField(blank=True, default="")

    class Meta:
        db_table = "pipeline_lead_stage_history"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["lead", "created_at"]),
        ]
