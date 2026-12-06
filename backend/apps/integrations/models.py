from django.db import models
from apps.common.models import UUIDTimeStampedModel


class IntegrationConnection(UUIDTimeStampedModel):
    """Extensible integration connector configuration per project."""

    PROVIDER_CHOICES = [
        ("website_forms", "Website Forms"),
        ("meta_lead_ads", "Meta Lead Ads"),
        ("google_ads", "Google Campaign Tracking"),
        ("whatsapp", "WhatsApp Business Platform"),
        ("email", "Email Provider"),
        ("rest_api", "External REST API"),
    ]

    STATUS_CHOICES = [
        ("awaiting_configuration", "Awaiting Configuration"),
        ("connected", "Connected"),
        ("error", "Error"),
        ("disabled", "Disabled"),
    ]

    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.CASCADE,
        related_name="integration_connections",
    )
    project = models.ForeignKey(
        "projects.Project",
        on_delete=models.CASCADE,
        related_name="integration_connections",
    )
    provider = models.CharField(max_length=40, choices=PROVIDER_CHOICES)
    name = models.CharField(max_length=120)
    status = models.CharField(max_length=32, choices=STATUS_CHOICES, default="awaiting_configuration")
    config = models.JSONField(default=dict, blank=True)
    encrypted_credentials = models.TextField(blank=True, default="")
    last_synced_at = models.DateTimeField(null=True, blank=True)
    last_error = models.TextField(blank=True, default="")
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "integrations_connection"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["project", "provider", "status"]),
        ]


class WebhookEvent(UUIDTimeStampedModel):
    """Stores inbound webhook payloads with idempotency, retry tracking, and replay support."""

    STATUS_CHOICES = [
        ("received", "Received"),
        ("processed", "Processed"),
        ("failed", "Failed"),
        ("retrying", "Retrying"),
    ]

    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.CASCADE,
        related_name="webhook_events",
    )
    project = models.ForeignKey(
        "projects.Project",
        on_delete=models.CASCADE,
        related_name="webhook_events",
    )
    connection = models.ForeignKey(
        IntegrationConnection,
        on_delete=models.CASCADE,
        related_name="webhook_events",
    )
    idempotency_key = models.CharField(max_length=160)
    event_type = models.CharField(max_length=100, default="lead.inbound")
    payload = models.JSONField(default=dict)
    headers = models.JSONField(default=dict, blank=True)
    signature_valid = models.BooleanField(default=False)
    status = models.CharField(max_length=24, choices=STATUS_CHOICES, default="received", db_index=True)
    retry_count = models.PositiveIntegerField(default=0)
    max_retries = models.PositiveIntegerField(default=3)
    error_message = models.TextField(blank=True, default="")
    processed_at = models.DateTimeField(null=True, blank=True)
    created_lead_id = models.UUIDField(null=True, blank=True)

    class Meta:
        db_table = "integrations_webhook_event"
        unique_together = [("connection", "idempotency_key")]
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["connection", "status"]),
        ]
