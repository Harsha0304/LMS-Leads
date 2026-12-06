from django.db.models import Count, Q, Sum
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.ai_engine.models import AIAgent
from apps.audit_logs.services import record_audit_log
from apps.leads.models import Lead
from apps.roles_permissions.permissions import (
    can_view_all_project_leads,
    get_accessible_organizations,
    get_accessible_projects,
    is_platform_admin,
    require_org_permission,
    require_project_permission,
)
from .models import CallRecord, CallingCampaign, TelephonyProvider
from .serializers import CallRecordSerializer, CallingCampaignSerializer, TelephonyProviderSerializer
from .services import complete_voice_call, handle_voice_turn, initiate_ai_voice_call, trigger_human_handover


class TelephonyProviderViewSet(viewsets.ModelViewSet):
    serializer_class = TelephonyProviderSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["organization", "provider", "status", "is_active"]

    def get_queryset(self):
        orgs = get_accessible_organizations(self.request.user)
        return TelephonyProvider.objects.filter(organization__in=orgs)

    def perform_create(self, serializer):
        project = serializer.validated_data.get("project")
        org = project.organization if project else serializer.validated_data.get("organization")
        if project:
            require_project_permission(self.request.user, project, "voice.manage")
        elif org:
            require_org_permission(self.request.user, org, "voice.manage")
        else:
            orgs = list(get_accessible_organizations(self.request.user))
            if not orgs:
                raise PermissionDenied("No accessible organization.")
            org = orgs[0]
            require_org_permission(self.request.user, org, "voice.manage")
        serializer.save(organization=org)


class CallingCampaignViewSet(viewsets.ModelViewSet):
    serializer_class = CallingCampaignSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["project", "status", "language"]

    def get_queryset(self):
        projects = get_accessible_projects(self.request.user)
        return (
            CallingCampaign.objects.select_related("project", "ai_agent")
            .filter(project__in=projects)
            .annotate(
                calls_initiated=Count("call_records", distinct=True),
                calls_completed=Count("call_records", filter=Q(call_records__status="completed"), distinct=True),
                qualified_count=Count("call_records", filter=Q(call_records__outcome="qualified"), distinct=True),
            )
            .order_by("-created_at")
        )

    def perform_create(self, serializer):
        project = serializer.validated_data["project"]
        require_project_permission(self.request.user, project, "voice.manage")
        serializer.save(organization=project.organization, created_by=self.request.user)

    @action(detail=True, methods=["post"])
    def start(self, request, pk=None):
        camp = self.get_object()
        require_project_permission(request.user, camp.project, "voice.manage")
        camp.status = "running"
        camp.kill_switch_triggered = False
        camp.save(update_fields=["status", "kill_switch_triggered", "updated_at"])
        return Response(CallingCampaignSerializer(camp).data)

    @action(detail=True, methods=["post"])
    def pause(self, request, pk=None):
        camp = self.get_object()
        require_project_permission(request.user, camp.project, "voice.manage")
        camp.status = "paused"
        camp.save(update_fields=["status", "updated_at"])
        return Response(CallingCampaignSerializer(camp).data)

    @action(detail=True, methods=["post"])
    def stop(self, request, pk=None):
        camp = self.get_object()
        require_project_permission(request.user, camp.project, "voice.manage")
        camp.status = "stopped"
        camp.kill_switch_triggered = True
        camp.save(update_fields=["status", "kill_switch_triggered", "updated_at"])
        record_audit_log(
            actor=request.user,
            organization=camp.organization,
            project=camp.project,
            action="voice.campaign_kill_switch",
            entity_type="CallingCampaign",
            entity_id=str(camp.id),
            request=request,
        )
        return Response(CallingCampaignSerializer(camp).data)

    @action(detail=True, methods=["get"])
    def metrics(self, request, pk=None):
        camp = self.get_object()
        calls = CallRecord.objects.filter(campaign=camp)
        total_cost = calls.aggregate(c=Sum("estimated_cost_usd"))["c"] or 0
        qualified = calls.filter(outcome="qualified").count()
        completed = calls.filter(status="completed").count()
        return Response(
            {
                "calls_initiated": calls.count(),
                "calls_connected": calls.filter(status__in=["connected", "completed"]).count(),
                "calls_completed": completed,
                "qualified_leads": qualified,
                "callback_requests": calls.filter(outcome="callback_requested").count(),
                "meetings_scheduled": calls.filter(outcome="meeting_requested").count(),
                "failed_calls": calls.filter(status="failed").count(),
                "total_estimated_cost_usd": float(total_cost),
                "cost_per_call_usd": round(float(total_cost) / calls.count(), 4) if calls.count() else 0.0,
                "cost_per_qualified_lead_usd": round(float(total_cost) / qualified, 4) if qualified else 0.0,
            }
        )


class CallRecordViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = CallRecordSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["project", "lead", "campaign", "status", "outcome", "handover_requested"]

    def get_queryset(self):
        user = self.request.user
        projects = get_accessible_projects(user)
        qs = CallRecord.objects.select_related("lead", "project", "campaign", "assigned_human", "summary", "transcript").filter(
            project__in=projects
        )
        if not is_platform_admin(user):
            view_all_ids = [p.id for p in projects if can_view_all_project_leads(user, p)]
            own_ids = [p.id for p in projects if p.id not in view_all_ids]
            if own_ids:
                qs = qs.filter(Q(project_id__in=view_all_ids) | (Q(project_id__in=own_ids) & (Q(assigned_human=user) | Q(lead__owner=user))))
        return qs

    @action(detail=False, methods=["post"], url_path="initiate")
    def initiate_call(self, request):
        lead_id = request.data.get("lead_id")
        lead = Lead.objects.select_related("project", "organization", "owner").filter(id=lead_id).first()
        if not lead or not get_accessible_projects(request.user).filter(id=lead.project_id).exists():
            raise PermissionDenied("Lead not found or inaccessible.")
        require_project_permission(request.user, lead.project, "voice.call")

        provider_id = request.data.get("telephony_provider_id")
        provider = TelephonyProvider.objects.filter(id=provider_id, organization=lead.organization).first() if provider_id else None
        camp_id = request.data.get("campaign_id")
        campaign = CallingCampaign.objects.filter(id=camp_id, project=lead.project).first() if camp_id else None
        agent_id = request.data.get("ai_agent_id")
        agent = AIAgent.objects.filter(id=agent_id, project=lead.project).first() if agent_id else None

        call = initiate_ai_voice_call(
            lead=lead,
            provider=provider,
            campaign=campaign,
            ai_agent=agent,
            language=request.data.get("language", ""),
            recording_consent=bool(request.data.get("recording_consent", False)),
            actor=request.user,
            request=request,
        )
        return Response(CallRecordSerializer(call).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"], url_path="handover")
    def handover(self, request, pk=None):
        call = self.get_object()
        require_project_permission(request.user, call.project, "voice.call")
        res = trigger_human_handover(call=call, reason=request.data.get("reason", "Manual handover triggered"))
        return Response({"call": CallRecordSerializer(call).data, **res})

    @action(detail=True, methods=["post"], url_path="turn")
    def process_turn(self, request, pk=None):
        call = self.get_object()
        require_project_permission(request.user, call.project, "voice.call")
        res = handle_voice_turn(
            call=call,
            customer_utterance=request.data.get("utterance", ""),
            silence_or_interrupted=bool(request.data.get("silence_or_interrupted", False)),
        )
        return Response(res)


class TelephonyWebhookView(APIView):
    """Receives asynchronous call status updates (answered, busy, no-answer, completed) from CPaaS."""

    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request, provider_id: str):
        provider = TelephonyProvider.objects.filter(id=provider_id, is_active=True).first()
        if not provider:
            return Response({"detail": "Provider not found."}, status=status.HTTP_404_NOT_FOUND)

        if provider.webhook_secret:
            provided = request.META.get("HTTP_X_TELEPHONY_SECRET", "")
            if provided != provider.webhook_secret:
                return Response({"detail": "Invalid webhook secret."}, status=status.HTTP_403_FORBIDDEN)

        call_sid = request.data.get("CallSid") or request.data.get("provider_call_sid") or ""
        call_id = request.data.get("call_id")
        call = (
            CallRecord.objects.filter(id=call_id).first()
            if call_id
            else CallRecord.objects.filter(provider_call_sid=call_sid, telephony_provider=provider).first()
        )
        if not call:
            return Response({"status": "ignored"}, status=status.HTTP_200_OK)

        status_raw = str(request.data.get("Status") or request.data.get("CallStatus") or "").lower()
        duration = int(request.data.get("Duration") or request.data.get("CallDuration") or 0)
        recording_url = request.data.get("RecordingUrl") or ""

        if status_raw in ("no-answer", "no_answer"):
            complete_voice_call(call=call, outcome="no_answer", duration_seconds=0)
        elif status_raw == "busy":
            complete_voice_call(call=call, outcome="busy", duration_seconds=0)
        elif status_raw in ("failed", "canceled"):
            complete_voice_call(call=call, outcome="failed", duration_seconds=0)
        elif status_raw == "completed":
            outcome = request.data.get("outcome") or call.outcome or "qualified"
            complete_voice_call(call=call, outcome=outcome, duration_seconds=duration, recording_url=recording_url)
        elif status_raw in ("in-progress", "ringing", "connected"):
            call.status = "connected" if status_raw == "in-progress" else status_raw
            call.save(update_fields=["status", "updated_at"])

        return Response({"status": "ok", "call_status": call.status, "outcome": call.outcome})
