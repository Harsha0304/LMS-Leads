from rest_framework import serializers
from .models import LeadStageHistory, PipelineStage


class PipelineStageSerializer(serializers.ModelSerializer):
    class Meta:
        model = PipelineStage
        fields = [
            "id",
            "organization",
            "project",
            "name",
            "code",
            "color",
            "order",
            "win_probability",
            "is_default",
            "is_won",
            "is_lost",
            "is_active",
            "allowed_next_stage_codes",
            "created_at",
        ]
        read_only_fields = ["id", "organization", "created_at"]


class LeadStageHistorySerializer(serializers.ModelSerializer):
    from_stage_name = serializers.CharField(source="from_stage.name", read_only=True, default=None)
    to_stage_name = serializers.CharField(source="to_stage.name", read_only=True)
    changed_by_name = serializers.CharField(source="changed_by.full_name", read_only=True, default="System")

    class Meta:
        model = LeadStageHistory
        fields = [
            "id",
            "lead",
            "from_stage",
            "from_stage_name",
            "to_stage",
            "to_stage_name",
            "changed_by",
            "changed_by_name",
            "note",
            "created_at",
        ]
