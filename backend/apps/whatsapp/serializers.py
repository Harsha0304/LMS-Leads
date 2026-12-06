from rest_framework import serializers
from apps.common.encryption import encrypt_secret
from .models import (
    WhatsAppAccount,
    WhatsAppConversation,
    WhatsAppMessage,
    WhatsAppPhoneNumber,
    WhatsAppTemplate,
    WhatsAppWebhookEvent,
)


class WhatsAppAccountSerializer(serializers.ModelSerializer):
    access_token = serializers.CharField(write_only=True, required=False, allow_blank=True)
    app_secret = serializers.CharField(write_only=True, required=False, allow_blank=True)
    has_access_token = serializers.SerializerMethodField()
    has_app_secret = serializers.SerializerMethodField()
    is_token_expiring_soon = serializers.SerializerMethodField()

    class Meta:
        model = WhatsAppAccount
        fields = [
            "id",
            "organization",
            "project",
            "name",
            "waba_id",
            "graph_api_version",
            "access_token",
            "app_secret",
            "has_access_token",
            "has_app_secret",
            "webhook_verify_token",
            "token_expires_at",
            "is_token_expiring_soon",
            "status",
            "last_health_check_at",
            "last_error",
            "is_active",
            "created_at",
        ]
        read_only_fields = ["id", "organization", "status", "last_health_check_at", "last_error", "created_at"]

    def get_has_access_token(self, obj) -> bool:
        return bool(obj.encrypted_access_token)

    def get_has_app_secret(self, obj) -> bool:
        return bool(obj.encrypted_app_secret)

    def get_is_token_expiring_soon(self, obj) -> bool:
        if not obj.token_expires_at:
            return False
        from django.utils import timezone
        return (obj.token_expires_at - timezone.now()).days <= 7

    def create(self, validated_data):
        tok = validated_data.pop("access_token", "")
        sec = validated_data.pop("app_secret", "")
        if tok:
            validated_data["encrypted_access_token"] = encrypt_secret(tok)
        if sec:
            validated_data["encrypted_app_secret"] = encrypt_secret(sec)
        validated_data["status"] = "connected" if (tok and validated_data.get("waba_id")) else "awaiting_credentials"
        return super().create(validated_data)

    def update(self, instance, validated_data):
        tok = validated_data.pop("access_token", None)
        sec = validated_data.pop("app_secret", None)
        instance = super().update(instance, validated_data)
        fields = []
        if tok is not None:
            instance.encrypted_access_token = encrypt_secret(tok) if tok else ""
            fields.append("encrypted_access_token")
        if sec is not None:
            instance.encrypted_app_secret = encrypt_secret(sec) if sec else ""
            fields.append("encrypted_app_secret")
        if fields:
            instance.status = "connected" if (instance.encrypted_access_token and instance.waba_id) else "awaiting_credentials"
            fields.append("status")
            instance.save(update_fields=fields + ["updated_at"])
        return instance


class WhatsAppPhoneNumberSerializer(serializers.ModelSerializer):
    account_name = serializers.CharField(source="account.name", read_only=True)
    project_name = serializers.CharField(source="project.name", read_only=True)

    class Meta:
        model = WhatsAppPhoneNumber
        fields = [
            "id",
            "organization",
            "project",
            "project_name",
            "account",
            "account_name",
            "phone_number_id",
            "display_phone_number",
            "verified_name",
            "quality_rating",
            "is_default",
            "is_active",
            "created_at",
        ]
        read_only_fields = ["id", "organization", "created_at"]


class WhatsAppTemplateSerializer(serializers.ModelSerializer):
    class Meta:
        model = WhatsAppTemplate
        fields = [
            "id",
            "organization",
            "project",
            "account",
            "name",
            "language",
            "category",
            "status",
            "body_text",
            "components",
            "parameter_mapping",
            "created_at",
        ]
        read_only_fields = ["id", "organization", "created_at"]


class WhatsAppMessageSerializer(serializers.ModelSerializer):
    sender_name = serializers.CharField(source="sender_user.full_name", read_only=True, default="")

    class Meta:
        model = WhatsAppMessage
        fields = [
            "id",
            "conversation",
            "sender_type",
            "sender_user",
            "sender_name",
            "direction",
            "message_type",
            "body",
            "template_name",
            "template_params",
            "media_url",
            "media_mime_type",
            "media_filename",
            "meta_message_id",
            "status",
            "error_code",
            "error_message",
            "retry_count",
            "sent_at",
            "delivered_at",
            "read_at",
            "created_at",
        ]


class WhatsAppConversationSerializer(serializers.ModelSerializer):
    lead_name = serializers.CharField(source="lead.full_name", read_only=True)
    lead_company = serializers.CharField(source="lead.company", read_only=True)
    lead_stage = serializers.CharField(source="lead.stage.name", read_only=True, default="")
    lead_score = serializers.IntegerField(source="lead.qualification_score", read_only=True)
    assigned_to_name = serializers.CharField(source="assigned_to.full_name", read_only=True, default=None)
    project_name = serializers.CharField(source="project.name", read_only=True)
    within_service_window = serializers.SerializerMethodField()

    class Meta:
        model = WhatsAppConversation
        fields = [
            "id",
            "organization",
            "project",
            "project_name",
            "phone_number",
            "lead",
            "lead_name",
            "lead_company",
            "lead_stage",
            "lead_score",
            "assigned_to",
            "assigned_to_name",
            "customer_phone",
            "customer_name",
            "status",
            "ai_mode",
            "human_takeover",
            "unread_count",
            "last_inbound_at",
            "last_message_at",
            "last_message_preview",
            "within_service_window",
            "internal_notes",
            "created_at",
        ]
        read_only_fields = ["id", "organization", "project", "created_at"]

    def get_within_service_window(self, obj) -> bool:
        return obj.is_within_service_window()


class WhatsAppWebhookEventSerializer(serializers.ModelSerializer):
    class Meta:
        model = WhatsAppWebhookEvent
        fields = ["id", "account", "idempotency_key", "event_type", "signature_valid", "status", "error_message", "created_at", "processed_at"]
