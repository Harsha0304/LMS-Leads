import json
from rest_framework import serializers
from apps.common.encryption import encrypt_secret
from .adapters import get_adapter
from .models import IntegrationConnection, WebhookEvent


class IntegrationConnectionSerializer(serializers.ModelSerializer):
    credentials = serializers.DictField(write_only=True, required=False, default=dict)
    has_credentials = serializers.SerializerMethodField()
    project_name = serializers.CharField(source="project.name", read_only=True)

    class Meta:
        model = IntegrationConnection
        fields = [
            "id",
            "organization",
            "project",
            "project_name",
            "provider",
            "name",
            "status",
            "config",
            "credentials",
            "has_credentials",
            "last_synced_at",
            "last_error",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "organization", "status", "last_synced_at", "last_error", "created_at", "updated_at"]

    def get_has_credentials(self, obj) -> bool:
        return bool(obj.encrypted_credentials)

    def create(self, validated_data):
        creds = validated_data.pop("credentials", {})
        if creds:
            validated_data["encrypted_credentials"] = encrypt_secret(json.dumps(creds))
        instance = super().create(validated_data)
        adapter = get_adapter(instance)
        instance.status = "connected" if (creds and adapter.has_required_credentials()) or not adapter.required_credential_keys else "awaiting_configuration"
        if not creds and adapter.required_credential_keys:
            instance.status = "awaiting_configuration"
        instance.save(update_fields=["status"])
        return instance

    def update(self, instance, validated_data):
        creds = validated_data.pop("credentials", None)
        instance = super().update(instance, validated_data)
        if creds is not None:
            instance.encrypted_credentials = encrypt_secret(json.dumps(creds)) if creds else ""
            adapter = get_adapter(instance)
            instance.status = "connected" if adapter.has_required_credentials() else "awaiting_configuration"
            instance.save(update_fields=["encrypted_credentials", "status", "updated_at"])
        return instance


class WebhookEventSerializer(serializers.ModelSerializer):
    connection_name = serializers.CharField(source="connection.name", read_only=True)
    provider = serializers.CharField(source="connection.provider", read_only=True)

    class Meta:
        model = WebhookEvent
        fields = [
            "id",
            "organization",
            "project",
            "connection",
            "connection_name",
            "provider",
            "idempotency_key",
            "event_type",
            "payload",
            "signature_valid",
            "status",
            "retry_count",
            "max_retries",
            "error_message",
            "processed_at",
            "created_lead_id",
            "created_at",
        ]
