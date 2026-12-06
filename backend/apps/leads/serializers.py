from django.utils import timezone
from rest_framework import serializers
from apps.custom_fields.serializers import LeadFieldValueSerializer
from .models import CSVImportJob, Lead


class LeadListSerializer(serializers.ModelSerializer):
    organization_name = serializers.CharField(source="organization.name", read_only=True)
    project_name = serializers.CharField(source="project.name", read_only=True)
    owner_name = serializers.CharField(source="owner.full_name", read_only=True, default=None)
    stage_name = serializers.CharField(source="stage.name", read_only=True, default=None)
    stage_color = serializers.CharField(source="stage.color", read_only=True, default="#1677ff")
    lead_source_name = serializers.CharField(source="lead_source.name", read_only=True, default=None)
    campaign_name = serializers.CharField(source="campaign.name", read_only=True, default=None)
    ageing_days = serializers.SerializerMethodField()

    class Meta:
        model = Lead
        fields = [
            "id",
            "organization",
            "organization_name",
            "project",
            "project_name",
            "owner",
            "owner_name",
            "stage",
            "stage_name",
            "stage_color",
            "lead_source",
            "lead_source_name",
            "campaign",
            "campaign_name",
            "full_name",
            "phone",
            "email",
            "company",
            "job_title",
            "status",
            "priority",
            "qualification_score",
            "deal_value",
            "is_potential_duplicate",
            "duplicate_of",
            "stage_entered_at",
            "first_response_at",
            "last_activity_at",
            "ageing_days",
            "next_followup_at",
            "is_archived",
            "created_at",
            "updated_at",
        ]

    def get_ageing_days(self, obj) -> int:
        ref = obj.stage_entered_at or obj.created_at
        if not ref:
            return 0
        return max(0, (timezone.now() - ref).days)


class LeadDetailSerializer(LeadListSerializer):
    field_values = LeadFieldValueSerializer(many=True, read_only=True)
    duplicate_of_name = serializers.CharField(source="duplicate_of.full_name", read_only=True, default=None)

    class Meta(LeadListSerializer.Meta):
        fields = LeadListSerializer.Meta.fields + [
            "normalized_phone",
            "normalized_email",
            "custom_data",
            "field_values",
            "notes",
            "consent_given",
            "consent_timestamp",
            "consent_text",
            "utm_source",
            "utm_medium",
            "utm_campaign",
            "utm_term",
            "utm_content",
            "duplicate_of_name",
            "won_at",
            "lost_at",
            "lost_reason",
            "created_by",
        ]


class LeadWriteSerializer(serializers.ModelSerializer):
    custom_fields = serializers.DictField(required=False, write_only=True, default=dict)

    class Meta:
        model = Lead
        fields = [
            "id",
            "project",
            "owner",
            "stage",
            "lead_source",
            "campaign",
            "full_name",
            "phone",
            "email",
            "company",
            "job_title",
            "status",
            "priority",
            "deal_value",
            "notes",
            "utm_source",
            "utm_medium",
            "utm_campaign",
            "utm_term",
            "utm_content",
            "custom_fields",
        ]

    def validate(self, attrs):
        if self.instance is None:
            phone = attrs.get("phone", "").strip()
            email = attrs.get("email", "").strip()
            if not phone and not email:
                raise serializers.ValidationError("Either phone or email address must be provided.")
        return attrs


class CSVImportJobSerializer(serializers.ModelSerializer):
    class Meta:
        model = CSVImportJob
        fields = [
            "id",
            "project",
            "file_name",
            "headers",
            "column_mapping",
            "status",
            "total_rows",
            "created_count",
            "duplicate_count",
            "failed_count",
            "failed_rows",
            "created_at",
        ]
