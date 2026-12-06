from rest_framework import serializers
from apps.accounts.serializers import UserSummarySerializer
from apps.roles_permissions.models import Role
from .models import OrganizationMembership, ProjectMembership


class OrganizationMembershipSerializer(serializers.ModelSerializer):
    user_detail = UserSummarySerializer(source="user", read_only=True)
    role_code = serializers.SlugRelatedField(
        source="role", slug_field="code", queryset=Role.objects.all()
    )
    role_name = serializers.CharField(source="role.name", read_only=True)

    class Meta:
        model = OrganizationMembership
        fields = [
            "id",
            "user",
            "user_detail",
            "organization",
            "role_code",
            "role_name",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class ProjectMembershipSerializer(serializers.ModelSerializer):
    user_detail = UserSummarySerializer(source="user", read_only=True)
    role_code = serializers.SlugRelatedField(
        source="role", slug_field="code", queryset=Role.objects.all()
    )
    role_name = serializers.CharField(source="role.name", read_only=True)

    class Meta:
        model = ProjectMembership
        fields = [
            "id",
            "user",
            "user_detail",
            "project",
            "role_code",
            "role_name",
            "is_active",
            "is_available_for_assignment",
            "last_accessed_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "last_accessed_at", "created_at", "updated_at"]
