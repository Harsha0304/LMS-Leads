from django.conf import settings as django_settings
from django.db import models
from django.utils.text import slugify
from apps.common.models import UUIDTimeStampedModel


def default_org_settings() -> dict:
    return {
        "currency": "INR",
        "date_format": "YYYY-MM-DD",
        "allow_duplicate_leads": True,
        "require_consent_on_public_forms": True,
        "white_label": {
            "brand_name": "",
            "logo_url": "",
            "primary_color": "#2563eb",
            "support_email": "",
            "hide_powered_by": False,
        },
    }


class Organization(UUIDTimeStampedModel):
    """Top-level tenant entity providing strict data isolation."""

    name = models.CharField(max_length=150, unique=True)
    slug = models.SlugField(max_length=160, unique=True, db_index=True)
    code = models.CharField(max_length=32, unique=True, db_index=True)
    domain = models.CharField(max_length=255, blank=True, default="")
    industry = models.CharField(max_length=100, blank=True, default="")
    logo_url = models.URLField(blank=True, default="")
    timezone = models.CharField(max_length=64, default="UTC")
    is_active = models.BooleanField(default=True, db_index=True)
    settings = models.JSONField(default=default_org_settings)
    created_by = models.ForeignKey(
        django_settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="created_organizations",
    )

    class Meta:
        db_table = "organizations_organization"
        ordering = ["name"]

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        if self.code:
            self.code = self.code.upper().strip()
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return self.name
