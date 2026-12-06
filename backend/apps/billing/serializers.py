from rest_framework import serializers
from .models import (
    AICreditLedger,
    BillingInvoice,
    OrganizationSubscription,
    ProjectUsageQuota,
    SubscriptionPlan,
)


class SubscriptionPlanSerializer(serializers.ModelSerializer):
    class Meta:
        model = SubscriptionPlan
        fields = [
            "id",
            "code",
            "name",
            "description",
            "monthly_price_usd",
            "monthly_ai_credits",
            "monthly_automation_runs",
            "monthly_voice_minutes",
            "max_projects",
            "max_users",
            "features",
            "is_active",
        ]


class OrganizationSubscriptionSerializer(serializers.ModelSerializer):
    plan_detail = SubscriptionPlanSerializer(source="plan", read_only=True)
    credits_remaining = serializers.IntegerField(read_only=True)
    organization_name = serializers.CharField(source="organization.name", read_only=True)

    class Meta:
        model = OrganizationSubscription
        fields = [
            "id",
            "organization",
            "organization_name",
            "plan",
            "plan_detail",
            "status",
            "trial_ends_at",
            "current_period_start",
            "current_period_end",
            "ai_credits_included",
            "ai_credits_topup",
            "ai_credits_used",
            "credits_remaining",
            "payment_provider",
            "billing_email",
            "onboarding_checklist",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "credits_remaining", "created_at", "updated_at"]


class ProjectUsageQuotaSerializer(serializers.ModelSerializer):
    project_name = serializers.CharField(source="project.name", read_only=True)

    class Meta:
        model = ProjectUsageQuota
        fields = [
            "id",
            "organization",
            "project",
            "project_name",
            "monthly_ai_credit_limit",
            "monthly_ai_credits_used",
            "monthly_automation_limit",
            "monthly_automations_used",
            "monthly_voice_minutes_limit",
            "monthly_voice_minutes_used",
            "period_month",
        ]
        read_only_fields = [
            "id",
            "organization",
            "project",
            "project_name",
            "monthly_ai_credits_used",
            "monthly_automations_used",
            "monthly_voice_minutes_used",
            "period_month",
        ]


class AICreditLedgerSerializer(serializers.ModelSerializer):
    project_name = serializers.CharField(source="project.name", read_only=True, default="")
    actor_email = serializers.CharField(source="actor.email", read_only=True, default="system")

    class Meta:
        model = AICreditLedger
        fields = [
            "id",
            "organization",
            "project",
            "project_name",
            "delta_credits",
            "reason",
            "actor_email",
            "metadata",
            "created_at",
        ]


class BillingInvoiceSerializer(serializers.ModelSerializer):
    class Meta:
        model = BillingInvoice
        fields = [
            "id",
            "organization",
            "invoice_number",
            "amount_usd",
            "currency",
            "status",
            "line_items",
            "provider",
            "provider_reference",
            "issued_at",
            "paid_at",
        ]
