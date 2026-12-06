from django.db import models
from apps.common.models import UUIDTimeStampedModel


class CustomFieldDefinition(UUIDTimeStampedModel):
    """Project-scoped configurable custom field definition."""

    TYPE_TEXT = "text"
    TYPE_NUMBER = "number"
    TYPE_DATE = "date"
    TYPE_BOOLEAN = "boolean"
    TYPE_SINGLE_SELECT = "single_select"
    TYPE_MULTI_SELECT = "multi_select"
    TYPE_URL = "url"
    TYPE_DOCUMENT_REF = "document_ref"

    FIELD_TYPE_CHOICES = [
        (TYPE_TEXT, "Text"),
        (TYPE_NUMBER, "Number"),
        (TYPE_DATE, "Date"),
        (TYPE_BOOLEAN, "Boolean"),
        (TYPE_SINGLE_SELECT, "Single Select"),
        (TYPE_MULTI_SELECT, "Multi Select"),
        (TYPE_URL, "URL"),
        (TYPE_DOCUMENT_REF, "Document Reference"),
    ]

    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.CASCADE,
        related_name="custom_field_definitions",
    )
    project = models.ForeignKey(
        "projects.Project",
        on_delete=models.CASCADE,
        related_name="custom_field_definitions",
    )
    field_key = models.SlugField(max_length=80)
    label = models.CharField(max_length=120)
    field_type = models.CharField(max_length=32, choices=FIELD_TYPE_CHOICES)
    is_required = models.BooleanField(default=False)
    show_in_public_form = models.BooleanField(default=True)
    options = models.JSONField(default=list, blank=True)
    validation_rules = models.JSONField(default=dict, blank=True)
    display_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)
    current_version_number = models.PositiveIntegerField(default=1)

    class Meta:
        db_table = "custom_fields_definition"
        unique_together = [("project", "field_key")]
        ordering = ["display_order", "label"]
        indexes = [
            models.Index(fields=["project", "is_active"]),
        ]

    def __str__(self) -> str:
        return f"{self.project.code}:{self.field_key} (v{self.current_version_number})"


class CustomFieldDefinitionVersion(UUIDTimeStampedModel):
    """Immutable version snapshot of a custom field definition."""

    definition = models.ForeignKey(
        CustomFieldDefinition,
        on_delete=models.CASCADE,
        related_name="versions",
    )
    version_number = models.PositiveIntegerField()
    label = models.CharField(max_length=120)
    field_type = models.CharField(max_length=32)
    is_required = models.BooleanField(default=False)
    options = models.JSONField(default=list, blank=True)
    validation_rules = models.JSONField(default=dict, blank=True)

    class Meta:
        db_table = "custom_fields_definition_version"
        unique_together = [("definition", "version_number")]
        ordering = ["-version_number"]


class LeadFieldValue(UUIDTimeStampedModel):
    """Persisted custom field value bound to the exact definition version used at capture."""

    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.CASCADE,
        related_name="lead_field_values",
    )
    project = models.ForeignKey(
        "projects.Project",
        on_delete=models.CASCADE,
        related_name="lead_field_values",
    )
    lead = models.ForeignKey(
        "leads.Lead",
        on_delete=models.CASCADE,
        related_name="field_values",
    )
    definition = models.ForeignKey(
        CustomFieldDefinition,
        on_delete=models.PROTECT,
        related_name="values",
    )
    definition_version = models.ForeignKey(
        CustomFieldDefinitionVersion,
        on_delete=models.PROTECT,
        related_name="values",
    )
    value_json = models.JSONField(null=True, blank=True)

    class Meta:
        db_table = "custom_fields_lead_field_value"
        unique_together = [("lead", "definition")]
        indexes = [
            models.Index(fields=["lead", "definition"]),
        ]
