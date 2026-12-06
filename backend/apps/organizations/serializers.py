from rest_framework import serializers
from .models import Organization


class OrganizationSerializer(serializers.ModelSerializer):
    project_count = serializers.IntegerField(read_only=True, default=0)
    member_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = Organization
        fields = [
            "id",
            "name",
            "slug",
            "code",
            "domain",
            "industry",
            "logo_url",
            "timezone",
            "is_active",
            "settings",
            "project_count",
            "member_count",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at", "project_count", "member_count"]
        extra_kwargs = {
            "slug": {"required": False, "allow_blank": True},
        }
