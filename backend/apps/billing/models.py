from django.conf import settings as django_settings
from django.db import models
from django.utils import timezone
from apps.common.models import UUIDTimeStampedModel


class SubscriptionPlan(UUIDTimeStampedModel):
    """Commercial SaaS pricing tier and feature entitlements."""

    code = models.CharField(max_length=40, unique=True, db_index=True)
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True, default="")
    monthly_price_usd = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    monthly_ai_credits = models.PositiveIntegerField(default=500)
    monthly_automation_runs = models.PositiveIntegerField(default=1000)
    monthly_voice_minutes = models.PositiveIntegerField(default=100)
    max_projects = models.PositiveIntegerField(default=3)
    max_users = models.PositiveIntegerField(default=10)
    features = models.JSONField(default=dict, blank=True)
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        db_table = "billing_subscription_plan"
        ordering = ["monthly_price_usd", "name"]

    def __str__(self) -> str:
        return f"{self.name} (${self.monthly_price_usd}/mo)"


class OrganizationSubscription(UUIDTimeStampedModel):
    """Active commercial subscription, trial state, and AI credit wallet per organization."""

    STATUS_CHOICES = [
        ("trialing", "Trialing"),
        ("active", "Active"),
        ("past_due", "Past Due"),
        ("cancelled", "Cancelled"),
        ("suspended", "Suspended"),
    ]
    PROVIDER_CHOICES = [
        ("awaiting_configuration", "Awaiting Gateway Credentials"),
        ("stripe", "Stripe"),
        ("razorpay", "Razorpay"),
        ("sandbox", "Sandbox Test Adapter"),
    ]

    organization = models.OneToOneField(
        "organizations.Organization",
        on_delete=models.CASCADE,
        related_name="subscription",
    )
    plan = models.ForeignKey(SubscriptionPlan, on_delete=models.PROTECT, related_name="subscriptions")
    status = models.CharField(max_length=24, choices=STATUS_CHOICES, default="trialing", db_index=True)
    trial_ends_at = models.DateTimeField(null=True, blank=True)
    current_period_start = models.DateTimeField(default=timezone.now)
    current_period_end = models.DateTimeField(null=True, blank=True)
    ai_credits_included = models.PositiveIntegerField(default=500)
    ai_credits_topup = models.PositiveIntegerField(default=0)
    ai_credits_used = models.PositiveIntegerField(default=0)
    payment_provider = models.CharField(
        max_length=32, choices=PROVIDER_CHOICES, default="awaiting_configuration"
    )
    provider_customer_id = models.CharField(max_length=120, blank=True, default="")
    provider_subscription_id = models.CharField(max_length=120, blank=True, default="")
    billing_email = models.EmailField(blank=True, default="")
    onboarding_checklist = models.JSONField(default=dict, blank=True)

    class Meta:
        db_table = "billing_org_subscription"

    @property
    def credits_remaining(self) -> int:
        return max(0, (self.ai_credits_included + self.ai_credits_topup) - self.ai_credits_used)


class ProjectUsageQuota(UUIDTimeStampedModel):
    """Per-project consumption tracking and optional tenant-admin sub-limits."""

    organization = models.ForeignKey("organizations.Organization", on_delete=models.CASCADE, related_name="project_quotas")
    project = models.OneToOneField("projects.Project", on_delete=models.CASCADE, related_name="usage_quota")
    monthly_ai_credit_limit = models.PositiveIntegerField(null=True, blank=True)
    monthly_ai_credits_used = models.PositiveIntegerField(default=0)
    monthly_automation_limit = models.PositiveIntegerField(null=True, blank=True)
    monthly_automations_used = models.PositiveIntegerField(default=0)
    monthly_voice_minutes_limit = models.PositiveIntegerField(null=True, blank=True)
    monthly_voice_minutes_used = models.PositiveIntegerField(default=0)
    period_month = models.CharField(max_length=7, blank=True, default="")

    class Meta:
        db_table = "billing_project_quota"


class AICreditLedger(UUIDTimeStampedModel):
    """Immutable ledger of AI credit grants, top-ups, and usage debits."""

    organization = models.ForeignKey("organizations.Organization", on_delete=models.CASCADE, related_name="credit_ledger")
    project = models.ForeignKey("projects.Project", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    delta_credits = models.IntegerField()
    reason = models.CharField(max_length=120)
    actor = models.ForeignKey(django_settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        db_table = "billing_credit_ledger"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["organization", "created_at"]),
        ]


class BillingInvoice(UUIDTimeStampedModel):
    """Invoice record prepared by subscription lifecycle events or gateway webhooks."""

    STATUS_CHOICES = [
        ("awaiting_gateway", "Awaiting Payment Gateway"),
        ("open", "Open"),
        ("paid", "Paid"),
        ("void", "Void"),
    ]

    organization = models.ForeignKey("organizations.Organization", on_delete=models.CASCADE, related_name="invoices")
    subscription = models.ForeignKey(OrganizationSubscription, on_delete=models.CASCADE, related_name="invoices")
    invoice_number = models.CharField(max_length=64, unique=True)
    amount_usd = models.DecimalField(max_digits=10, decimal_places=2)
    currency = models.CharField(max_length=8, default="USD")
    status = models.CharField(max_length=24, choices=STATUS_CHOICES, default="awaiting_gateway", db_index=True)
    line_items = models.JSONField(default=list, blank=True)
    provider = models.CharField(max_length=32, default="awaiting_configuration")
    provider_reference = models.CharField(max_length=150, blank=True, default="")
    issued_at = models.DateTimeField(default=timezone.now)
    paid_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "billing_invoice"
        ordering = ["-issued_at"]
