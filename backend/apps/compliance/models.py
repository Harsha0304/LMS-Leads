from django.conf import settings
from django.db import models
from apps.common.models import UUIDTimeStampedModel
from apps.common.utils import normalize_email, normalize_phone


class CommunicationPreference(UUIDTimeStampedModel):
    """Customer-level opt-in, language, and opt-out controls per lead."""

    LANGUAGE_CHOICES = [
        ("en", "English"),
        ("hi", "Hindi"),
        ("kn", "Kannada"),
    ]

    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.CASCADE,
        related_name="communication_preferences",
    )
    project = models.ForeignKey(
        "projects.Project",
        on_delete=models.CASCADE,
        related_name="communication_preferences",
    )
    lead = models.OneToOneField(
        "leads.Lead",
        on_delete=models.CASCADE,
        related_name="communication_preference",
    )
    whatsapp_opt_in = models.BooleanField(default=False)
    whatsapp_opt_in_at = models.DateTimeField(null=True, blank=True)
    voice_call_opt_in = models.BooleanField(default=False)
    voice_call_opt_in_at = models.DateTimeField(null=True, blank=True)
    email_opt_in = models.BooleanField(default=True)
    preferred_language = models.CharField(max_length=10, choices=LANGUAGE_CHOICES, default="en")
    opted_out_all = models.BooleanField(default=False, db_index=True)
    opted_out_at = models.DateTimeField(null=True, blank=True)
    opt_out_reason = models.CharField(max_length=255, blank=True, default="")

    class Meta:
        db_table = "compliance_communication_preference"
        indexes = [
            models.Index(fields=["organization", "project", "opted_out_all"]),
        ]


class SuppressionList(UUIDTimeStampedModel):
    """Organization/project suppression & DND registry preventing unsolicited outreach."""

    CHANNEL_CHOICES = [
        ("all", "All Channels"),
        ("whatsapp", "WhatsApp"),
        ("voice", "Voice Calling"),
        ("email", "Email"),
    ]
    REASON_CHOICES = [
        ("user_stop", "Customer Opt-Out (STOP)"),
        ("dnd", "TRAI / DND Registered"),
        ("complaint", "Customer Complaint"),
        ("invalid_number", "Invalid Contact Number"),
        ("manual", "Manual Compliance Block"),
    ]

    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.CASCADE,
        related_name="suppression_entries",
    )
    project = models.ForeignKey(
        "projects.Project",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="suppression_entries",
    )
    phone = models.CharField(max_length=40, blank=True, default="")
    normalized_phone = models.CharField(max_length=40, blank=True, default="", db_index=True)
    email = models.EmailField(blank=True, default="")
    normalized_email = models.EmailField(blank=True, default="", db_index=True)
    channel = models.CharField(max_length=24, choices=CHANNEL_CHOICES, default="all", db_index=True)
    reason = models.CharField(max_length=32, choices=REASON_CHOICES, default="user_stop")
    notes = models.TextField(blank=True, default="")
    is_active = models.BooleanField(default=True, db_index=True)
    added_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )

    class Meta:
        db_table = "compliance_suppression_list"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["organization", "normalized_phone", "is_active"]),
            models.Index(fields=["organization", "normalized_email", "is_active"]),
        ]

    def save(self, *args, **kwargs):
        self.normalized_phone = normalize_phone(self.phone)
        self.normalized_email = normalize_email(self.email)
        super().save(*args, **kwargs)


class CallConsent(UUIDTimeStampedModel):
    """Tracks explicit calling and recording consent and retention expiry."""

    CONSENT_TYPES = [
        ("calling", "Automated AI Calling"),
        ("recording", "Call Recording & Transcript"),
    ]

    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.CASCADE,
        related_name="call_consents",
    )
    project = models.ForeignKey(
        "projects.Project",
        on_delete=models.CASCADE,
        related_name="call_consents",
    )
    lead = models.ForeignKey(
        "leads.Lead",
        on_delete=models.CASCADE,
        related_name="call_consents",
    )
    consent_type = models.CharField(max_length=24, choices=CONSENT_TYPES)
    granted = models.BooleanField(default=False)
    disclosure_text = models.TextField(blank=True, default="")
    captured_at = models.DateTimeField(auto_now_add=True)
    retention_until = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "compliance_call_consent"
        ordering = ["-captured_at"]


class DataRetentionPolicy(UUIDTimeStampedModel):
    """Organization data retention & automated anonymization rules (GDPR / DPDP)."""

    organization = models.OneToOneField(
        "organizations.Organization",
        on_delete=models.CASCADE,
        related_name="retention_policy",
    )
    lead_retention_days = models.PositiveIntegerField(default=730)
    call_recording_retention_days = models.PositiveIntegerField(default=180)
    transcript_retention_days = models.PositiveIntegerField(default=365)
    auto_anonymize_lost_leads = models.BooleanField(default=True)
    last_enforced_at = models.DateTimeField(null=True, blank=True)
    last_summary = models.JSONField(default=dict, blank=True)

    class Meta:
        db_table = "compliance_data_retention_policy"
