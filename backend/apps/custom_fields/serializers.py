from rest_framework import serializers
from .models import CustomFieldDefinition, CustomFieldDefinitionVersion, LeadFieldValue


class CustomFieldDefinitionVersionSerializer(serializers.ModelSerializer):
    class Meta:
        model = CustomFieldDefinitionVersion
        fields = ["id", "version_number", "label", "field_type", "is_required", "options", "validation_rules", "created_at"]


class CustomFieldDefinitionSerializer(serializers.ModelSerializer):
    versions = CustomFieldDefinitionVersionSerializer(many=True, read_only=True)

    class Meta:
        model = CustomFieldDefinition
        fields = [
            "id",
            "organization",
            "project",
            "field_key",
            "label",
            "field_type",
            "is_required",
            "show_in_public_form",
            "options",
            "validation_rules",
            "display_order",
            "is_active",
            "current_version_number",
            "versions",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "organization", "current_version_number", "created_at", "updated_at"]


class LeadFieldValueSerializer(serializers.ModelSerializer):
    field_key = serializers.CharField(source="definition.field_key", read_only=True)
    label = serializers.CharField(source="definition_version.label", read_only=True)
    field_type = serializers.CharField(source="definition_version.field_type", read_only=True)
    options = serializers.JSONField(source="definition_version.options", read_only=True)
    version_number = serializers.IntegerField(source="definition_version.version_number", read_only=True)

    class Meta:
        model = LeadFieldValue
        fields = ["id", "field_key", "label", "field_type", "options", "version_number", "value_json", "updated_at"]
