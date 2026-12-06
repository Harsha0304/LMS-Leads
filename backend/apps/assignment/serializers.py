from rest_framework import serializers
from .models import AssignmentHistory


class AssignmentHistorySerializer(serializers.ModelSerializer):
    previous_owner_name = serializers.CharField(source="previous_owner.full_name", read_only=True, default=None)
    new_owner_name = serializers.CharField(source="new_owner.full_name", read_only=True, default=None)
    assigned_by_name = serializers.CharField(source="assigned_by.full_name", read_only=True, default="System")

    class Meta:
        model = AssignmentHistory
        fields = [
            "id",
            "lead",
            "previous_owner",
            "previous_owner_name",
            "new_owner",
            "new_owner_name",
            "assigned_by",
            "assigned_by_name",
            "assignment_type",
            "reason",
            "created_at",
        ]
