from rest_framework import serializers
from .models import CallConsent, CommunicationPreference, DataRetentionPolicy, SuppressionList


class CommunicationPreferenceSerializer(serializers.ModelSerializer):
    lead_name = serializers.CharField(source="lead.full_name", read_only=True)

    class Meta:
        model = CommunicationPreference
        fields = [
            "id",
            "organization",
            "project",
            "lead",
            "lead_name",
            "whatsapp_opt_in",
            "whatsapp_opt_in_at",
            "voice_call_opt_in",
            "voice_call_opt_in_at",
            "email_opt_in",
            "preferred_language",
            "opted_out_all",
            "opted_out_at",
            "opt_out_reason",
            "updated_at",
        ]
        read_only_fields = ["id", "organization", "project", "opted_out_at", "updated_at"]


class SuppressionListSerializer(serializers.ModelSerializer):
    class Meta:
        model = SuppressionList
        fields = [
            "id",
            "organization",
            "project",
            "phone",
            "normalized_phone",
            "email",
            "channel",
            "reason",
            "notes",
            "is_active",
            "created_at",
        ]
        read_only_fields = ["id", "organization", "normalized_phone", "created_at"]


class CallConsentSerializer(serializers.ModelSerializer):
    class Meta:
        model = CallConsent
        fields = [
            "id",
            "organization",
            "project",
            "lead",
            "consent_type",
            "granted",
            "disclosure_text",
            "captured_at",
            "retention_until",
        ]
        read_only_fields = ["id", "organization", "project", "captured_at"]


class DataRetentionPolicySerializer(serializers.ModelSerializer):
    class Meta:
        model = DataRetentionPolicy
        fields = [
            "id",
            "organization",
            "lead_retention_days",
            "call_recording_retention_days",
            "transcript_retention_days",
            "auto_anonymize_lost_leads",
            "last_enforced_at",
            "last_summary",
            "updated_at",
        ]
        read_only_fields = ["id", "last_enforced_at", "last_summary", "updated_at"]
