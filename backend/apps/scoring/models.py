from django.db import models
from apps.common.models import UUIDTimeStampedModel


class LeadScoringRule(UUIDTimeStampedModel):
    """Configurable lead qualification scoring rule per project."""

    OPERATOR_CHOICES = [
        ("exists", "Field Is Present"),
        ("equals", "Equals"),
        ("contains", "Contains"),
    ]

    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.CASCADE,
        related_name="scoring_rules",
    )
    project = models.ForeignKey(
        "projects.Project",
        on_delete=models.CASCADE,
        related_name="scoring_rules",
    )
    name = models.CharField(max_length=120)
    field_name = models.CharField(max_length=80)
    operator = models.CharField(max_length=24, choices=OPERATOR_CHOICES, default="exists")
    expected_value = models.CharField(max_length=255, blank=True, default="")
    points = models.IntegerField(default=10)
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "scoring_rule"
        ordering = ["-points", "name"]
