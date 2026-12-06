from rest_framework import serializers
from .models import Activity


class ActivitySerializer(serializers.ModelSerializer):
    actor_name = serializers.CharField(source="actor.full_name", read_only=True, default="System")
    lead_name = serializers.CharField(source="lead.full_name", read_only=True)

    class Meta:
        model = Activity
        fields = [
            "id",
            "organization",
            "project",
            "lead",
            "lead_name",
            "actor",
            "actor_name",
            "activity_type",
            "subject",
            "description",
            "outcome",
            "duration_minutes",
            "occurred_at",
            "created_at",
        ]
        read_only_fields = ["id", "organization", "project", "actor", "created_at"]
