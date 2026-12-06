from rest_framework import serializers
from .models import LeadSource


class LeadSourceSerializer(serializers.ModelSerializer):
    class Meta:
        model = LeadSource
        fields = ["id", "organization", "project", "name", "code", "channel", "is_active", "created_at"]
        read_only_fields = ["id", "organization", "created_at"]
