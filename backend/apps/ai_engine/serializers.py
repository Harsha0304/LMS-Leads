from rest_framework import serializers
from apps.common.encryption import encrypt_secret
from .models import (
    AIAgent,
    AIAgentKnowledge,
    AILeadAnalysis,
    AILeadScoreHistory,
    AIProviderConfiguration,
    AIScoringRuleConfig,
    AIUsageLog,
)


class AIProviderConfigurationSerializer(serializers.ModelSerializer):
    api_key = serializers.CharField(write_only=True, required=False, allow_blank=True)
    has_api_key = serializers.SerializerMethodField()

    class Meta:
        model = AIProviderConfiguration
        fields = [
            "id",
            "organization",
            "project",
            "provider",
            "name",
            "api_key",
            "has_api_key",
            "api_base_url",
            "default_model",
            "temperature",
            "max_tokens",
            "timeout_seconds",
            "max_retries",
            "rate_limit_rpm",
            "input_cost_per_1m",
            "output_cost_per_1m",
            "daily_budget_usd",
            "monthly_budget_usd",
            "auto_pause_on_budget",
            "status",
            "last_error",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "organization", "status", "last_error", "created_at", "updated_at"]

    def get_has_api_key(self, obj) -> bool:
        return bool(obj.encrypted_api_key)

    def create(self, validated_data):
        raw_key = validated_data.pop("api_key", "")
        if raw_key:
            validated_data["encrypted_api_key"] = encrypt_secret(raw_key)
            validated_data["status"] = "connected"
        else:
            validated_data["status"] = "awaiting_credentials"
        return super().create(validated_data)

    def update(self, instance, validated_data):
        raw_key = validated_data.pop("api_key", None)
        instance = super().update(instance, validated_data)
        if raw_key is not None:
            instance.encrypted_api_key = encrypt_secret(raw_key) if raw_key else ""
            instance.status = "connected" if raw_key else "awaiting_credentials"
            instance.last_error = ""
            instance.save(update_fields=["encrypted_api_key", "status", "last_error", "updated_at"])
        return instance


class AIAgentSerializer(serializers.ModelSerializer):
    project_name = serializers.CharField(source="project.name", read_only=True)
    provider_name = serializers.CharField(source="provider_config.name", read_only=True, default="")

    class Meta:
        model = AIAgent
        fields = [
            "id",
            "organization",
            "project",
            "project_name",
            "provider_config",
            "provider_name",
            "name",
            "agent_type",
            "description",
            "model_override",
            "system_instructions",
            "qualification_questions",
            "language",
            "operating_mode",
            "allowed_actions",
            "blocked_fields",
            "daily_token_limit",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "organization", "created_at", "updated_at"]


class AIAgentKnowledgeSerializer(serializers.ModelSerializer):
    chunk_count = serializers.SerializerMethodField()

    class Meta:
        model = AIAgentKnowledge
        fields = [
            "id",
            "organization",
            "project",
            "agent",
            "title",
            "doc_type",
            "file",
            "raw_text",
            "chunk_count",
            "version_number",
            "is_indexed",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "organization", "version_number", "is_indexed", "created_at", "updated_at"]

    def get_chunk_count(self, obj) -> int:
        return len(obj.chunks or [])


class AIUsageLogSerializer(serializers.ModelSerializer):
    agent_name = serializers.CharField(source="agent.name", read_only=True, default="")

    class Meta:
        model = AIUsageLog
        fields = [
            "id",
            "organization",
            "project",
            "provider_config",
            "agent",
            "agent_name",
            "lead",
            "model",
            "operation",
            "input_tokens",
            "output_tokens",
            "total_tokens",
            "estimated_cost_usd",
            "cost_is_estimated",
            "latency_ms",
            "status",
            "error_message",
            "created_at",
        ]


class AILeadAnalysisSerializer(serializers.ModelSerializer):
    class Meta:
        model = AILeadAnalysis
        fields = [
            "id",
            "lead",
            "requirement",
            "product_interest",
            "budget",
            "timeline",
            "location",
            "concerns",
            "interaction_summary",
            "intent",
            "next_best_action",
            "recommended_reply",
            "confidence",
            "source_references",
            "analyzed_at",
        ]


class AIScoringRuleConfigSerializer(serializers.ModelSerializer):
    class Meta:
        model = AIScoringRuleConfig
        fields = ["id", "organization", "project", "code", "label", "points", "rule_version", "is_active"]
        read_only_fields = ["id", "organization"]


class AILeadScoreHistorySerializer(serializers.ModelSerializer):
    class Meta:
        model = AILeadScoreHistory
        fields = [
            "id",
            "lead",
            "score",
            "classification",
            "reasoning_summary",
            "rule_version",
            "applied_rules",
            "explainability",
            "created_at",
        ]
