from rest_framework import serializers
from .models import LeadScoringRule


class LeadScoringRuleSerializer(serializers.ModelSerializer):
    class Meta:
        model = LeadScoringRule
        fields = [
            "id",
            "organization",
            "project",
            "name",
            "field_name",
            "operator",
            "expected_value",
            "points",
            "is_active",
            "created_at",
        ]
        read_only_fields = ["id", "organization", "created_at"]
