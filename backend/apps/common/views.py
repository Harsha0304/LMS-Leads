import time
from django.core.cache import cache
from django.db import connections
from django.db.models import Q
from django.db.utils import OperationalError
from drf_spectacular.utils import extend_schema
from rest_framework import serializers, status, viewsets
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.campaigns.models import Campaign
from apps.leads.models import Lead
from apps.roles_permissions.permissions import get_accessible_projects, is_platform_admin
from apps.whatsapp.models import WhatsAppConversation
from .middleware import get_metrics_snapshot
from .models import SavedView


class HealthCheckView(APIView):
    """Lightweight service and database readiness probe."""

    permission_classes = [AllowAny]
    authentication_classes = []

    @extend_schema(summary="Health check", responses={200: dict, 503: dict})
    def get(self, request):
        try:
            with connections["default"].cursor() as cursor:
                cursor.execute("SELECT 1")
                cursor.fetchone()
            db_ok = True
        except OperationalError:
            db_ok = False

        http_status = status.HTTP_200_OK if db_ok else status.HTTP_503_SERVICE_UNAVAILABLE
        return Response(
            {
                "status": "ok" if db_ok else "degraded",
                "database": "connected" if db_ok else "unreachable",
            },
            status=http_status,
        )


class DeepHealthCheckView(APIView):
    """Deep dependency check verifying database, cache, and queue telemetry."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        t0 = time.monotonic()
        db_ok = False
        try:
            with connections["default"].cursor() as cursor:
                cursor.execute("SELECT 1")
                cursor.fetchone()
            db_ok = True
        except OperationalError:
            db_ok = False

        cache_ok = False
        try:
            cache.set("salesos:health_ping", "pong", timeout=10)
            cache_ok = cache.get("salesos:health_ping") == "pong"
        except Exception:
            cache_ok = False

        duration_ms = round((time.monotonic() - t0) * 1000, 2)
        overall_ok = db_ok and cache_ok
        return Response(
            {
                "status": "ok" if overall_ok else "degraded",
                "database": "connected" if db_ok else "unreachable",
                "cache": "ok" if cache_ok else "degraded",
                "check_latency_ms": duration_ms,
                "metrics": get_metrics_snapshot(),
            },
            status=status.HTTP_200_OK if overall_ok else status.HTTP_503_SERVICE_UNAVAILABLE,
        )


class OperationalMetricsView(APIView):
    """Platform-admin operational metrics for latency, 5xx errors, and failed webhooks."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        if not is_platform_admin(request.user):
            raise PermissionDenied("Platform admin access required.")
        from apps.automation.models import AutomationExecution
        from apps.whatsapp.models import WhatsAppWebhookEvent

        return Response(
            {
                "http": get_metrics_snapshot(),
                "queues": {
                    "failed_whatsapp_webhooks": WhatsAppWebhookEvent.objects.filter(status="failed").count(),
                    "pending_automation_approvals": AutomationExecution.objects.filter(status="awaiting_approval").count(),
                    "failed_automations": AutomationExecution.objects.filter(status="failed").count(),
                },
            }
        )


class GlobalSearchView(APIView):
    """Tenant-isolated Command+K global search across leads, projects, campaigns, and WhatsApp chats."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        q = str(request.query_params.get("q") or "").strip()
        if len(q) < 2:
            return Response({"results": []})

        projects = get_accessible_projects(request.user)
        leads = (
            Lead.objects.select_related("project")
            .filter(project__in=projects, is_archived=False)
            .filter(Q(full_name__icontains=q) | Q(email__icontains=q) | Q(phone__icontains=q) | Q(company__icontains=q))[:6]
        )
        campaigns = Campaign.objects.select_related("project").filter(project__in=projects, name__icontains=q)[:4]
        matched_projects = projects.filter(Q(name__icontains=q) | Q(code__icontains=q))[:4]
        chats = (
            WhatsAppConversation.objects.select_related("lead", "project")
            .filter(project__in=projects)
            .filter(Q(customer_name__icontains=q) | Q(customer_phone__icontains=q))[:4]
        )

        results = []
        for lead_item in leads:
            results.append(
                {
                    "type": "lead",
                    "id": str(lead_item.id),
                    "title": lead_item.full_name,
                    "subtitle": f"{lead_item.company or lead_item.phone or lead_item.email} • {lead_item.project.name}",
                    "route": f"/leads/{lead_item.id}",
                }
            )
        for p in matched_projects:
            results.append(
                {
                    "type": "project",
                    "id": str(p.id),
                    "title": p.name,
                    "subtitle": f"Project ({p.code})",
                    "route": "/leads",
                }
            )
        for c in campaigns:
            results.append(
                {
                    "type": "campaign",
                    "id": str(c.id),
                    "title": c.name,
                    "subtitle": f"Campaign • {c.project.name}",
                    "route": "/campaigns",
                }
            )
        for ch in chats:
            results.append(
                {
                    "type": "whatsapp",
                    "id": str(ch.id),
                    "title": ch.customer_name or ch.customer_phone,
                    "subtitle": f"WhatsApp • {ch.project.name}",
                    "route": "/whatsapp",
                }
            )
        return Response({"results": results})


class SavedViewSerializer(serializers.ModelSerializer):
    class Meta:
        model = SavedView
        fields = ["id", "organization", "project", "module", "name", "filters", "is_default", "created_at"]
        read_only_fields = ["id", "organization", "created_at"]


class SavedViewViewSet(viewsets.ModelViewSet):
    serializer_class = SavedViewSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["module", "project"]
    pagination_class = None

    def get_queryset(self):
        projects = get_accessible_projects(self.request.user)
        return SavedView.objects.filter(user=self.request.user).filter(Q(project__isnull=True) | Q(project__in=projects))

    def perform_create(self, serializer):
        project = serializer.validated_data.get("project")
        if project:
            if not get_accessible_projects(self.request.user).filter(id=project.id).exists():
                raise PermissionDenied("Project outside permitted scope.")
            org = project.organization
        else:
            from apps.roles_permissions.permissions import get_accessible_organizations

            org = get_accessible_organizations(self.request.user).first()
            if not org:
                raise PermissionDenied("No accessible organization.")
        serializer.save(user=self.request.user, organization=org)
