from datetime import timedelta
import secrets
from django.db import transaction
from django.db.models import F
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied

from apps.audit_logs.services import record_audit_log
from .models import (
    AICreditLedger,
    BillingInvoice,
    OrganizationSubscription,
    ProjectUsageQuota,
    SubscriptionPlan,
)


DEFAULT_PLANS = [
    {
        "code": "starter",
        "name": "Starter",
        "description": "Multi-project lead management with core AI qualification & WhatsApp Cloud inbox.",
        "monthly_price_usd": 49,
        "monthly_ai_credits": 500,
        "monthly_automation_runs": 1000,
        "monthly_voice_minutes": 60,
        "max_projects": 3,
        "max_users": 10,
        "features": {
            "white_label": False,
            "voice_calling": False,
            "visual_automation": True,
            "advanced_intelligence": False,
            "mfa_enforced": False,
        },
    },
    {
        "code": "growth",
        "name": "Growth SalesOS",
        "description": "Full SalesOS: SLA monitoring, revenue forecast, AI voice campaigns, and RAG knowledge base.",
        "monthly_price_usd": 149,
        "monthly_ai_credits": 3000,
        "monthly_automation_runs": 10000,
        "monthly_voice_minutes": 500,
        "max_projects": 15,
        "max_users": 50,
        "features": {
            "white_label": True,
            "voice_calling": True,
            "visual_automation": True,
            "advanced_intelligence": True,
            "mfa_enforced": False,
        },
    },
    {
        "code": "enterprise",
        "name": "Enterprise AI SalesOS",
        "description": "Unlimited scale, custom white-label portals, retention policies, SLA guarantees, and dedicated support.",
        "monthly_price_usd": 499,
        "monthly_ai_credits": 15000,
        "monthly_automation_runs": 100000,
        "monthly_voice_minutes": 3000,
        "max_projects": 200,
        "max_users": 500,
        "features": {
            "white_label": True,
            "voice_calling": True,
            "visual_automation": True,
            "advanced_intelligence": True,
            "mfa_enforced": True,
        },
    },
]


def seed_default_plans() -> list[SubscriptionPlan]:
    plans = []
    for spec in DEFAULT_PLANS:
        plan, _ = SubscriptionPlan.objects.update_or_create(code=spec["code"], defaults=spec)
        plans.append(plan)
    return plans


def ensure_org_subscription(organization) -> OrganizationSubscription:
    """Return or initialize a 14-day Growth trial subscription for an organization."""
    sub = OrganizationSubscription.objects.filter(organization=organization).select_related("plan").first()
    if sub:
        return sub
    plans = seed_default_plans()
    growth = next((p for p in plans if p.code == "growth"), plans[0])
    now = timezone.now()
    sub = OrganizationSubscription.objects.create(
        organization=organization,
        plan=growth,
        status="trialing",
        trial_ends_at=now + timedelta(days=14),
        current_period_start=now,
        current_period_end=now + timedelta(days=30),
        ai_credits_included=growth.monthly_ai_credits,
        onboarding_checklist={
            "org_configured": True,
            "project_configured": organization.projects.exists(),
            "ai_configured": False,
            "whatsapp_connected": False,
            "first_automation_active": False,
        },
    )
    AICreditLedger.objects.create(
        organization=organization,
        delta_credits=growth.monthly_ai_credits,
        reason="Initial trial AI credit allocation",
        metadata={"plan": growth.code},
    )
    return sub


def get_or_create_project_quota(project) -> ProjectUsageQuota:
    current_month = timezone.now().strftime("%Y-%m")
    quota, _ = ProjectUsageQuota.objects.get_or_create(
        project=project,
        defaults={
            "organization": project.organization,
            "period_month": current_month,
        },
    )
    if quota.period_month != current_month:
        quota.period_month = current_month
        quota.monthly_ai_credits_used = 0
        quota.monthly_automations_used = 0
        quota.monthly_voice_minutes_used = 0
        quota.save(
            update_fields=[
                "period_month",
                "monthly_ai_credits_used",
                "monthly_automations_used",
                "monthly_voice_minutes_used",
                "updated_at",
            ]
        )
    return quota


def check_and_consume_ai_credits(*, organization, project=None, credits: int = 1, reason: str = "AI execution", actor=None) -> OrganizationSubscription:
    """Verify active trial/subscription and deduct AI credits atomically."""
    sub = ensure_org_subscription(organization)
    if sub.status in ("suspended", "cancelled"):
        raise PermissionDenied(f"Subscription status is '{sub.status}'. AI operations are paused.")
    if sub.status == "trialing" and sub.trial_ends_at and timezone.now() > sub.trial_ends_at:
        raise PermissionDenied("Organization trial period has expired. Please activate a subscription plan.")
    if sub.credits_remaining < credits:
        raise PermissionDenied("Insufficient organization AI credits. Top up credits or upgrade your plan.")

    if project is not None:
        quota = get_or_create_project_quota(project)
        if quota.monthly_ai_credit_limit and (quota.monthly_ai_credits_used + credits) > quota.monthly_ai_credit_limit:
            raise PermissionDenied(
                f"Project monthly AI credit cap ({quota.monthly_ai_credit_limit}) reached."
            )
        ProjectUsageQuota.objects.filter(pk=quota.pk).update(
            monthly_ai_credits_used=F("monthly_ai_credits_used") + credits
        )

    with transaction.atomic():
        OrganizationSubscription.objects.filter(pk=sub.pk).update(
            ai_credits_used=F("ai_credits_used") + credits
        )
        AICreditLedger.objects.create(
            organization=organization,
            project=project,
            delta_credits=-credits,
            reason=reason,
            actor=actor,
        )
    sub.refresh_from_db()
    return sub


def consume_automation_quota(*, project) -> ProjectUsageQuota:
    """Verify plan & project monthly automation run limits before running a rule."""
    sub = ensure_org_subscription(project.organization)
    if sub.status in ("suspended", "cancelled"):
        raise PermissionDenied(f"Subscription status is '{sub.status}'. Automations are paused.")
    quota = get_or_create_project_quota(project)
    limit = quota.monthly_automation_limit or sub.plan.monthly_automation_runs
    if limit and quota.monthly_automations_used >= limit:
        raise PermissionDenied(f"Monthly automation limit ({limit}) reached for project '{project.name}'.")
    ProjectUsageQuota.objects.filter(pk=quota.pk).update(
        monthly_automations_used=F("monthly_automations_used") + 1
    )
    quota.refresh_from_db()
    return quota


def grant_ai_credits(*, organization, credits: int, reason: str, actor=None, project=None) -> OrganizationSubscription:
    sub = ensure_org_subscription(organization)
    OrganizationSubscription.objects.filter(pk=sub.pk).update(ai_credits_topup=F("ai_credits_topup") + credits)
    AICreditLedger.objects.create(
        organization=organization,
        project=project,
        delta_credits=credits,
        reason=reason,
        actor=actor,
    )
    sub.refresh_from_db()
    record_audit_log(
        actor=actor,
        organization=organization,
        project=project,
        action="billing.credits_granted",
        entity_type="OrganizationSubscription",
        entity_id=str(sub.id),
        metadata={"credits": credits, "reason": reason},
    )
    return sub


def create_plan_invoice(*, subscription: OrganizationSubscription, plan: SubscriptionPlan, provider: str) -> BillingInvoice:
    return BillingInvoice.objects.create(
        organization=subscription.organization,
        subscription=subscription,
        invoice_number=f"INV-{subscription.organization.code}-{secrets.token_hex(3).upper()}",
        amount_usd=plan.monthly_price_usd,
        currency="USD",
        status="awaiting_gateway",
        provider=provider,
        line_items=[{"description": f"{plan.name} Monthly Subscription", "amount_usd": float(plan.monthly_price_usd)}],
    )
