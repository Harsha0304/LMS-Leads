from rest_framework import serializers
from .models import Campaign, CampaignMetric


class CampaignMetricSerializer(serializers.ModelSerializer):
    class Meta:
        model = CampaignMetric
        fields = ["id", "campaign", "metric_date", "impressions", "clicks", "leads_count", "converted_count", "spend"]


class CampaignSerializer(serializers.ModelSerializer):
    lead_source_name = serializers.CharField(source="lead_source.name", read_only=True, default="")
    lead_count = serializers.IntegerField(read_only=True, default=0)
    converted_count = serializers.IntegerField(read_only=True, default=0)
    conversion_rate = serializers.SerializerMethodField()

    class Meta:
        model = Campaign
        fields = [
            "id",
            "organization",
            "project",
            "lead_source",
            "lead_source_name",
            "name",
            "code",
            "channel",
            "budget",
            "spend",
            "start_date",
            "end_date",
            "status",
            "utm_source",
            "utm_medium",
            "utm_campaign",
            "description",
            "lead_count",
            "converted_count",
            "conversion_rate",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "organization", "created_at", "updated_at"]

    def get_conversion_rate(self, obj) -> float:
        total = getattr(obj, "lead_count", 0) or 0
        won = getattr(obj, "converted_count", 0) or 0
        if total == 0:
            return 0.0
        return round((won / total) * 100, 2)
