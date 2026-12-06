import json
from rest_framework import serializers
from apps.common.encryption import encrypt_secret
from .models import CallRecord, CallSummary, CallTranscript, CallingCampaign, TelephonyProvider


class TelephonyProviderSerializer(serializers.ModelSerializer):
    credentials = serializers.DictField(write_only=True, required=False, default=dict)
    has_credentials = serializers.SerializerMethodField()

    class Meta:
        model = TelephonyProvider
        fields = [
            "id",
            "organization",
            "project",
            "provider",
            "name",
            "credentials",
            "has_credentials",
            "caller_id",
            "rate_per_minute_usd",
            "calling_hours_start",
            "calling_hours_end",
            "timezone",
            "enforce_trai_hours",
            "status",
            "last_error",
            "is_active",
            "created_at",
        ]
        read_only_fields = ["id", "organization", "status", "last_error", "created_at"]

    def get_has_credentials(self, obj) -> bool:
        return bool(obj.encrypted_credentials)

    def create(self, validated_data):
        creds = validated_data.pop("credentials", {})
        if creds:
            validated_data["encrypted_credentials"] = encrypt_secret(json.dumps(creds))
            validated_data["status"] = "connected"
        else:
            validated_data["status"] = "awaiting_credentials"
        return super().create(validated_data)

    def update(self, instance, validated_data):
        creds = validated_data.pop("credentials", None)
        instance = super().update(instance, validated_data)
        if creds is not None:
            instance.encrypted_credentials = encrypt_secret(json.dumps(creds)) if creds else ""
            instance.status = "connected" if creds else "awaiting_credentials"
            instance.save(update_fields=["encrypted_credentials", "status", "updated_at"])
        return instance


class CallingCampaignSerializer(serializers.ModelSerializer):
    project_name = serializers.CharField(source="project.name", read_only=True)
    agent_name = serializers.CharField(source="ai_agent.name", read_only=True, default="")
    calls_initiated = serializers.IntegerField(read_only=True, default=0)
    calls_completed = serializers.IntegerField(read_only=True, default=0)
    qualified_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = CallingCampaign
        fields = [
            "id",
            "organization",
            "project",
            "project_name",
            "telephony_provider",
            "ai_agent",
            "agent_name",
            "name",
            "description",
            "script_intro",
            "qualification_questions",
            "language",
            "schedule_start",
            "schedule_end",
            "max_attempts",
            "retry_interval_minutes",
            "escalation_conditions",
            "status",
            "kill_switch_triggered",
            "calls_initiated",
            "calls_completed",
            "qualified_count",
            "created_at",
        ]
        read_only_fields = ["id", "organization", "kill_switch_triggered", "created_at"]


class CallSummarySerializer(serializers.ModelSerializer):
    recommended_owner_name = serializers.CharField(source="recommended_owner.full_name", read_only=True, default=None)

    class Meta:
        model = CallSummary
        fields = [
            "id",
            "customer_name",
            "enquiry",
            "requirements",
            "budget",
            "timeline",
            "location",
            "interest_level",
            "objections",
            "next_action",
            "recommended_owner",
            "recommended_owner_name",
            "outcome",
        ]


class CallTranscriptSerializer(serializers.ModelSerializer):
    class Meta:
        model = CallTranscript
        fields = ["id", "turns", "full_text", "language", "created_at"]


class CallRecordSerializer(serializers.ModelSerializer):
    lead_name = serializers.CharField(source="lead.full_name", read_only=True)
    project_name = serializers.CharField(source="project.name", read_only=True)
    campaign_name = serializers.CharField(source="campaign.name", read_only=True, default="")
    assigned_human_name = serializers.CharField(source="assigned_human.full_name", read_only=True, default=None)
    summary = CallSummarySerializer(read_only=True)
    transcript = CallTranscriptSerializer(read_only=True)

    class Meta:
        model = CallRecord
        fields = [
            "id",
            "organization",
            "project",
            "project_name",
            "lead",
            "lead_name",
            "telephony_provider",
            "campaign",
            "campaign_name",
            "ai_agent",
            "assigned_human",
            "assigned_human_name",
            "direction",
            "to_number",
            "from_number",
            "provider_call_sid",
            "language",
            "status",
            "outcome",
            "duration_seconds",
            "attempt_number",
            "estimated_cost_usd",
            "recording_consent_granted",
            "recording_url",
            "handover_requested",
            "handover_status",
            "started_at",
            "ended_at",
            "error_message",
            "summary",
            "transcript",
            "created_at",
        ]
