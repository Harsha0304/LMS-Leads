from datetime import timedelta
import secrets
from django.conf import settings as django_settings
from django.db import models
from django.utils import timezone
from apps.common.models import UUIDTimeStampedModel


def default_verify_token() -> str:
    return f"wa_verify_{secrets.token_urlsafe(16)}"


class WhatsAppAccount(UUIDTimeStampedModel):
    """Meta WhatsApp Business Account (WABA) connection scoped to org/project."""

    STATUS_CHOICES = [
        ("awaiting_credentials", "Awaiting Credentials"),
        ("connected", "Connected"),
        ("token_expired", "Token Expired"),
        ("error", "Error"),
        ("disconnected", "Disconnected"),
    ]

    organization = models.ForeignKey("organizations.Organization", on_delete=models.CASCADE, related_name="whatsapp_accounts")
    project = models.ForeignKey("projects.Project", null=True, blank=True, on_delete=models.CASCADE, related_name="whatsapp_accounts")
    name = models.CharField(max_length=120)
    waba_id = models.CharField(max_length=80, blank=True, default="")
    graph_api_version = models.CharField(max_length=16, default="v22.0")
    encrypted_access_token = models.TextField(blank=True, default="")
    encrypted_app_secret = models.TextField(blank=True, default="")
    webhook_verify_token = models.CharField(max_length=120, default=default_verify_token)
    token_expires_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=32, choices=STATUS_CHOICES, default="awaiting_credentials", db_index=True)
    last_health_check_at = models.DateTimeField(null=True, blank=True)
    last_error = models.TextField(blank=True, default="")
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "whatsapp_account"
        ordering = ["-created_at"]


class WhatsAppPhoneNumber(UUIDTimeStampedModel):
    """Registered WhatsApp Business Phone Number ID bound to a project."""

    organization = models.ForeignKey("organizations.Organization", on_delete=models.CASCADE, related_name="whatsapp_phone_numbers")
    project = models.ForeignKey("projects.Project", on_delete=models.CASCADE, related_name="whatsapp_phone_numbers")
    account = models.ForeignKey(WhatsAppAccount, on_delete=models.CASCADE, related_name="phone_numbers")
    phone_number_id = models.CharField(max_length=80, unique=True, db_index=True)
    display_phone_number = models.CharField(max_length=40)
    verified_name = models.CharField(max_length=120, blank=True, default="")
    quality_rating = models.CharField(max_length=24, default="UNKNOWN")
    is_default = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "whatsapp_phone_number"
        ordering = ["display_phone_number"]


class WhatsAppTemplate(UUIDTimeStampedModel):
    """Meta-approved WhatsApp message template for outbound engagement outside 24h window."""

    CATEGORY_CHOICES = [
        ("UTILITY", "Utility"),
        ("MARKETING", "Marketing"),
        ("AUTHENTICATION", "Authentication"),
    ]
    STATUS_CHOICES = [
        ("APPROVED", "Approved"),
        ("PENDING", "Pending"),
        ("REJECTED", "Rejected"),
    ]

    organization = models.ForeignKey("organizations.Organization", on_delete=models.CASCADE, related_name="whatsapp_templates")
    project = models.ForeignKey("projects.Project", on_delete=models.CASCADE, related_name="whatsapp_templates")
    account = models.ForeignKey(WhatsAppAccount, on_delete=models.CASCADE, related_name="templates")
    name = models.CharField(max_length=120)
    language = models.CharField(max_length=20, default="en")
    category = models.CharField(max_length=24, choices=CATEGORY_CHOICES, default="UTILITY")
    status = models.CharField(max_length=24, choices=STATUS_CHOICES, default="APPROVED")
    body_text = models.TextField(blank=True, default="")
    components = models.JSONField(default=list, blank=True)
    parameter_mapping = models.JSONField(default=dict, blank=True)

    class Meta:
        db_table = "whatsapp_template"
        unique_together = [("account", "name", "language")]
        ordering = ["name"]


class WhatsAppConversation(UUIDTimeStampedModel):
    """Centralized inbox thread strictly linked to organization, project, and lead."""

    STATUS_CHOICES = [
        ("open", "Open"),
        ("pending", "Pending"),
        ("resolved", "Resolved"),
        ("closed", "Closed"),
    ]
    AI_MODE_CHOICES = [
        ("off", "AI OFF"),
        ("assist", "AI ASSIST"),
        ("auto", "AI AUTO"),
    ]

    organization = models.ForeignKey("organizations.Organization", on_delete=models.CASCADE, related_name="whatsapp_conversations")
    project = models.ForeignKey("projects.Project", on_delete=models.CASCADE, related_name="whatsapp_conversations")
    phone_number = models.ForeignKey(WhatsAppPhoneNumber, on_delete=models.CASCADE, related_name="conversations")
    lead = models.ForeignKey("leads.Lead", on_delete=models.CASCADE, related_name="whatsapp_conversations")
    assigned_to = models.ForeignKey(
        django_settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="assigned_whatsapp_chats"
    )
    customer_phone = models.CharField(max_length=40, db_index=True)
    customer_name = models.CharField(max_length=160, blank=True, default="")
    status = models.CharField(max_length=24, choices=STATUS_CHOICES, default="open", db_index=True)
    ai_mode = models.CharField(max_length=16, choices=AI_MODE_CHOICES, default="assist")
    human_takeover = models.BooleanField(default=False)
    human_takeover_at = models.DateTimeField(null=True, blank=True)
    human_takeover_by = models.ForeignKey(
        django_settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    unread_count = models.PositiveIntegerField(default=0)
    last_inbound_at = models.DateTimeField(null=True, blank=True)
    last_message_at = models.DateTimeField(null=True, blank=True, db_index=True)
    last_message_preview = models.CharField(max_length=255, blank=True, default="")
    internal_notes = models.JSONField(default=list, blank=True)

    class Meta:
        db_table = "whatsapp_conversation"
        unique_together = [("phone_number", "lead")]
        ordering = ["-last_message_at", "-created_at"]
        indexes = [
            models.Index(fields=["project", "status", "last_message_at"]),
            models.Index(fields=["project", "assigned_to"]),
        ]

    def is_within_service_window(self) -> bool:
        if not self.last_inbound_at:
            return False
        return (timezone.now() - self.last_inbound_at) <= timedelta(hours=24)


class WhatsAppMessage(UUIDTimeStampedModel):
    """Individual inbound/outbound WhatsApp message with Cloud API delivery status."""

    DIRECTION_CHOICES = [("inbound", "Inbound"), ("outbound", "Outbound")]
    SENDER_TYPES = [
        ("customer", "Customer"),
        ("human_agent", "Human Agent"),
        ("ai_agent", "AI Assistant"),
        ("system", "System"),
    ]
    MESSAGE_TYPES = [
        ("text", "Text"),
        ("template", "Template"),
        ("image", "Image"),
        ("document", "Document"),
        ("audio", "Audio"),
        ("interactive", "Interactive"),
    ]
    STATUS_CHOICES = [
        ("queued", "Queued"),
        ("sent", "Sent"),
        ("delivered", "Delivered"),
        ("read", "Read"),
        ("failed", "Failed"),
    ]

    organization = models.ForeignKey("organizations.Organization", on_delete=models.CASCADE, related_name="whatsapp_messages")
    project = models.ForeignKey("projects.Project", on_delete=models.CASCADE, related_name="whatsapp_messages")
    conversation = models.ForeignKey(WhatsAppConversation, on_delete=models.CASCADE, related_name="messages")
    sender_type = models.CharField(max_length=24, choices=SENDER_TYPES, default="customer")
    sender_user = models.ForeignKey(
        django_settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    direction = models.CharField(max_length=16, choices=DIRECTION_CHOICES, db_index=True)
    message_type = models.CharField(max_length=24, choices=MESSAGE_TYPES, default="text")
    body = models.TextField(blank=True, default="")
    template_name = models.CharField(max_length=120, blank=True, default="")
    template_params = models.JSONField(default=dict, blank=True)
    media_url = models.URLField(blank=True, default="")
    media_mime_type = models.CharField(max_length=100, blank=True, default="")
    media_filename = models.CharField(max_length=200, blank=True, default="")
    meta_message_id = models.CharField(max_length=160, blank=True, default="", db_index=True)
    status = models.CharField(max_length=24, choices=STATUS_CHOICES, default="queued", db_index=True)
    error_code = models.CharField(max_length=64, blank=True, default="")
    error_message = models.TextField(blank=True, default="")
    retry_count = models.PositiveIntegerField(default=0)
    sent_at = models.DateTimeField(null=True, blank=True)
    delivered_at = models.DateTimeField(null=True, blank=True)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "whatsapp_message"
        ordering = ["created_at"]
        indexes = [
            models.Index(fields=["conversation", "created_at"]),
            models.Index(fields=["meta_message_id"]),
        ]


class WhatsAppWebhookEvent(UUIDTimeStampedModel):
    """Idempotent audit log of Meta Cloud API webhook deliveries."""

    STATUS_CHOICES = [("received", "Received"), ("processed", "Processed"), ("failed", "Failed")]

    organization = models.ForeignKey(
        "organizations.Organization", null=True, blank=True, on_delete=models.SET_NULL, related_name="whatsapp_webhooks"
    )
    account = models.ForeignKey(
        WhatsAppAccount, null=True, blank=True, on_delete=models.SET_NULL, related_name="webhook_events"
    )
    idempotency_key = models.CharField(max_length=180, unique=True, db_index=True)
    event_type = models.CharField(max_length=64, default="messages")
    payload = models.JSONField(default=dict)
    signature_valid = models.BooleanField(default=False)
    status = models.CharField(max_length=24, choices=STATUS_CHOICES, default="received")
    error_message = models.TextField(blank=True, default="")
    processed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "whatsapp_webhook_event"
        ordering = ["-created_at"]
