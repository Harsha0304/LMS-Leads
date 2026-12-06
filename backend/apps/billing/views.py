from django.utils import timezone
from rest_framework import viewsets
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.audit_logs.services import record_audit_log
from apps.leads.models import Lead
from apps.memberships.models import OrganizationMembership
from apps.organizations.models import Organization
from apps.roles_permissions.permissions import (
    get_accessible_organizations,
    get_accessible_projects,
    is_platform_admin,
    require_org_permission,
)
from apps.whatsapp.models import WhatsAppWebhookEvent
from .adapters import get_payment_adapter
from .models import (
    AICreditLedger,
    BillingInvoice,
    ProjectUsageQuota,
    SubscriptionPlan,
)
from .serializers import (
    AICreditLedgerSerializer,
    BillingInvoiceSerializer,
    OrganizationSubscriptionSerializer,
    ProjectUsageQuotaSerializer,
    SubscriptionPlanSerializer,
)
from .services import (
    create_plan_invoice,
    ensure_org_subscription,
    get_or_create_project_quota,
    grant_ai_credits,
    seed_default_plans,
)


class SubscriptionPlanViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = SubscriptionPlanSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = None

    def get_queryset(self):
        seed_default_plans()
        return SubscriptionPlan.objects.filter(is_active=True).order_by("monthly_price_usd")


class BillingOverviewView(APIView):
    """Organization subscription, quotas, invoices, credit ledger, and white-label settings."""

    permission_classes = [IsAuthenticated]

    def _resolve_org(self, request):
        org_id = request.query_params.get("organization_id") or request.data.get("organization_id")
        orgs = get_accessible_organizations(request.user)
        org = orgs.filter(id=org_id).first() if org_id else orgs.first()
        if not org:
            raise PermissionDenied("Organization not found or outside permitted scope.")
        require_org_permission(request.user, org, "billing.view")
        return org

    def get(self, request):
        org = self._resolve_org(request)
        sub = ensure_org_subscription(org)
        projects = get_accessible_projects(request.user, organization_id=org.id)
        quotas = [get_or_create_project_quota(p) for p in projects]
        ledger = AICreditLedger.objects.filter(organization=org).select_related("project", "actor")[:25]
        invoices = BillingInvoice.objects.filter(organization=org)[:15]
        stripe_adapter = get_payment_adapter("stripe")
        razorpay_adapter = get_payment_adapter("razorpay")
        return Response(
            {
                "subscription": OrganizationSubscriptionSerializer(sub).data,
                "project_quotas": ProjectUsageQuotaSerializer(quotas, many=True).data,
                "credit_ledger": AICreditLedgerSerializer(ledger, many=True).data,
                "invoices": BillingInvoiceSerializer(invoices, many=True).data,
                "white_label": org.settings.get("white_label", {}),
                "payment_gateways": [
                    {"provider": "stripe", "configured": stripe_adapter.is_configured(), "status": "ready" if stripe_adapter.is_configured() else "awaiting_credentials"},
                    {"provider": "razorpay", "configured": razorpay_adapter.is_configured(), "status": "ready" if razorpay_adapter.is_configured() else "awaiting_credentials"},
                ],
            }
        )


class SubscriptionActionView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, action_name: str):
        org_id = request.data.get("organization_id")
        orgs = get_accessible_organizations(request.user)
        org = orgs.filter(id=org_id).first() if org_id else orgs.first()
        if not org:
            raise PermissionDenied("Organization not found or outside permitted scope.")
        require_org_permission(request.user, org, "billing.manage")
        sub = ensure_org_subscription(org)

        if action_name == "change-plan":
            plan_code = request.data.get("plan_code")
            provider = request.data.get("payment_provider", "stripe")
            plan = SubscriptionPlan.objects.filter(code=plan_code, is_active=True).first()
            if not plan:
                raise ValidationError({"plan_code": "Valid active plan code is required."})
            adapter = get_payment_adapter(provider)
            checkout = adapter.create_checkout_session(
                organization=org,
                plan=plan,
                return_url=request.data.get("return_url", "/billing"),
            )
            sub.plan = plan
            sub.ai_credits_included = plan.monthly_ai_credits
            sub.payment_provider = provider if adapter.is_configured() else "awaiting_configuration"
            if request.data.get("billing_email"):
                sub.billing_email = request.data["billing_email"]
            sub.save()
            inv = create_plan_invoice(subscription=sub, plan=plan, provider=sub.payment_provider)
            record_audit_log(
                actor=request.user,
                organization=org,
                action="billing.plan_changed",
                entity_type="OrganizationSubscription",
                entity_id=str(sub.id),
                request=request,
                metadata={"plan_code": plan.code, "gateway_status": checkout["status"]},
            )
            return Response(
                {
                    "subscription": OrganizationSubscriptionSerializer(sub).data,
                    "gateway_result": checkout,
                    "invoice": BillingInvoiceSerializer(inv).data,
                }
            )

        if action_name == "grant-credits":
            if not is_platform_admin(request.user):
                raise PermissionDenied("Only platform administrators can grant complimentary AI credits.")
            credits = int(request.data.get("credits", 0))
            if credits <= 0 or credits > 100000:
                raise ValidationError({"credits": "Credits must be between 1 and 100,000."})
            reason = str(request.data.get("reason") or "Platform admin credit adjustment")[:120]
            updated = grant_ai_credits(organization=org, credits=credits, reason=reason, actor=request.user)
            return Response({"subscription": OrganizationSubscriptionSerializer(updated).data})

        if action_name == "cancel":
            sub.status = "cancelled"
            sub.save(update_fields=["status", "updated_at"])
            record_audit_log(
                actor=request.user,
                organization=org,
                action="billing.cancelled",
                entity_type="OrganizationSubscription",
                entity_id=str(sub.id),
                request=request,
            )
            return Response({"subscription": OrganizationSubscriptionSerializer(sub).data})

        if action_name == "reactivate":
            sub.status = "trialing" if sub.payment_provider == "awaiting_configuration" else "active"
            sub.save(update_fields=["status", "updated_at"])
            return Response({"subscription": OrganizationSubscriptionSerializer(sub).data})

        if action_name == "onboarding":
            step_key = str(request.data.get("step", "")).strip()
            done = bool(request.data.get("completed", True))
            if step_key:
                checklist = dict(sub.onboarding_checklist or {})
                checklist[step_key] = done
                sub.onboarding_checklist = checklist
                sub.save(update_fields=["onboarding_checklist", "updated_at"])
            return Response({"onboarding_checklist": sub.onboarding_checklist})

        if action_name == "white-label":
            if not (sub.plan.features or {}).get("white_label") and not is_platform_admin(request.user):
                raise PermissionDenied("Current subscription plan does not include White-Label branding.")
            settings_data = dict(org.settings or {})
            wl = dict(settings_data.get("white_label") or {})
            for key in ("brand_name", "logo_url", "primary_color", "support_email"):
                if key in request.data:
                    wl[key] = str(request.data.get(key) or "")[:250]
            if "hide_powered_by" in request.data:
                wl["hide_powered_by"] = bool(request.data.get("hide_powered_by"))
            settings_data["white_label"] = wl
            org.settings = settings_data
            if wl.get("logo_url"):
                org.logo_url = wl["logo_url"]
            org.save(update_fields=["settings", "logo_url", "updated_at"])
            record_audit_log(
                actor=request.user,
                organization=org,
                action="org.white_label_updated",
                entity_type="Organization",
                entity_id=str(org.id),
                request=request,
            )
            return Response({"white_label": wl})

        raise ValidationError({"detail": f"Unsupported billing action '{action_name}'."})


class ProjectUsageQuotaViewSet(viewsets.ModelViewSet):
    serializer_class = ProjectUsageQuotaSerializer
    permission_classes = [IsAuthenticated]
    http_method_names = ["get", "patch"]

    def get_queryset(self):
        projects = get_accessible_projects(self.request.user)
        return ProjectUsageQuota.objects.filter(project__in=projects).select_related("project").order_by("project__name")

    def perform_update(self, serializer):
        quota = self.get_object()
        require_org_permission(self.request.user, quota.organization, "billing.manage")
        serializer.save()


class PlatformAdminDiagnosticsView(APIView):
    """Audited platform-admin support diagnostics without raw PII tampering."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        if not is_platform_admin(request.user):
            raise PermissionDenied("Platform Super Admin access required.")
        rows = []
        for org in Organization.objects.all().order_by("name"):
            sub = ensure_org_subscription(org)
            rows.append(
                {
                    "organization_id": str(org.id),
                    "organization_name": org.name,
                    "code": org.code,
                    "plan_code": sub.plan.code,
                    "subscription_status": sub.status,
                    "credits_used": sub.ai_credits_used,
                    "credits_remaining": sub.credits_remaining,
                    "trial_ends_at": sub.trial_ends_at,
                    "active_projects": org.projects.filter(is_active=True).count(),
                    "active_members": OrganizationMembership.objects.filter(organization=org, is_active=True).count(),
                    "total_leads": Lead.objects.filter(organization=org, is_archived=False).count(),
                    "failed_whatsapp_webhooks_24h": WhatsAppWebhookEvent.objects.filter(
                        account__organization=org,
                        status="failed",
                        created_at__gte=timezone.now() - timezone.timedelta(hours=24),
                    ).count(),
                }
            )
        return Response({"tenants": rows})
