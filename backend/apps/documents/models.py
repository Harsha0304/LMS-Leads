import os
from django.conf import settings
from django.db import models
from apps.common.models import UUIDTimeStampedModel


def lead_document_upload_path(instance, filename: str) -> str:
    safe_name = os.path.basename(filename)
    return f"documents/{instance.organization_id}/{instance.project_id}/{instance.lead_id}/{safe_name}"


class Document(UUIDTimeStampedModel):
    """Tenant-isolated file attachment linked to a lead."""

    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.CASCADE,
        related_name="documents",
    )
    project = models.ForeignKey(
        "projects.Project",
        on_delete=models.CASCADE,
        related_name="documents",
    )
    lead = models.ForeignKey(
        "leads.Lead",
        on_delete=models.CASCADE,
        related_name="documents",
    )
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="uploaded_documents",
    )
    file = models.FileField(upload_to=lead_document_upload_path, max_length=500)
    original_filename = models.CharField(max_length=255)
    content_type = models.CharField(max_length=120, blank=True, default="")
    file_size = models.PositiveIntegerField(default=0)
    description = models.CharField(max_length=255, blank=True, default="")

    class Meta:
        db_table = "documents_document"
        ordering = ["-created_at"]
