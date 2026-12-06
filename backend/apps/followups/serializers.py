from rest_framework import serializers
from .models import FollowUpTask


class FollowUpTaskSerializer(serializers.ModelSerializer):
    assigned_to_name = serializers.CharField(source="assigned_to.full_name", read_only=True, default=None)
    lead_name = serializers.CharField(source="lead.full_name", read_only=True)
    lead_phone = serializers.CharField(source="lead.phone", read_only=True)
    project_name = serializers.CharField(source="project.name", read_only=True)
    is_overdue = serializers.BooleanField(read_only=True)

    class Meta:
        model = FollowUpTask
        fields = [
            "id",
            "organization",
            "project",
            "project_name",
            "lead",
            "lead_name",
            "lead_phone",
            "assigned_to",
            "assigned_to_name",
            "created_by",
            "title",
            "description",
            "due_at",
            "reminder_at",
            "reminder_sent",
            "status",
            "outcome",
            "completed_at",
            "is_overdue",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "organization", "project", "created_by", "reminder_sent", "completed_at", "created_at", "updated_at"]
