from datetime import timedelta
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.audit_logs.services import record_audit_log
from apps.leads.models import Lead
from apps.roles_permissions.permissions import (
    get_accessible_organizations,
    get_accessible_projects,
    require_org_permission,
    require_project_permission,
)
from .models import CallConsent, CommunicationPreference, DataRetentionPolicy, SuppressionList
from .serializers import (
    CallConsentSerializer,
    CommunicationPreferenceSerializer,
    DataRetentionPolicySerializer,
    SuppressionListSerializer,
)
from .services import record_opt_out


class CommunicationPreferenceViewSet(viewsets.ModelViewSet):
    serializer_class = CommunicationPreferenceSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["project", "lead", "opted_out_all", "whatsapp_opt_in", "voice_call_opt_in"]

    def get_queryset(self):
        projects = get_accessible_projects(self.request.user)
        return CommunicationPreference.objects.select_related("lead").filter(project__in=projects)

    def perform_create(self, serializer):
        lead = serializer.validated_data["lead"]
        if not get_accessible_projects(self.request.user).filter(id=lead.project_id).exists():
            raise PermissionDenied("Lead is outside your permitted projects.")
        require_project_permission(self.request.user, lead.project, "compliance.manage")
        now = timezone.now()
        serializer.save(
            organization=lead.organization,
            project=lead.project,
            whatsapp_opt_in_at=now if serializer.validated_data.get("whatsapp_opt_in") else None,
            voice_call_opt_in_at=now if serializer.validated_data.get("voice_call_opt_in") else None,
        )

    def perform_update(self, serializer):
        instance = self.get_object()
        require_project_permission(self.request.user, instance.project, "compliance.manage")
        serializer.save()


class SuppressionListViewSet(viewsets.ModelViewSet):
    serializer_class = SuppressionListSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["organization", "project", "channel", "reason", "is_active"]
    search_fields = ["phone", "email", "notes"]

    def get_queryset(self):
        orgs = get_accessible_organizations(self.request.user)
        return SuppressionList.objects.filter(organization__in=orgs)

    def perform_create(self, serializer):
        project = serializer.validated_data.get("project")
        if project:
            require_project_permission(self.request.user, project, "compliance.manage")
            org = project.organization
        else:
            orgs = list(get_accessible_organizations(self.request.user))
            if not orgs:
                raise PermissionDenied("No accessible organization.")
            org = orgs[0]
            require_org_permission(self.request.user, org, "compliance.manage")
        serializer.save(organization=org, added_by=self.request.user)

    @action(detail=False, methods=["post"], url_path="opt-out")
    def opt_out(self, request):
        lead_id = request.data.get("lead_id")
        lead = None
        if lead_id:
            lead = Lead.objects.select_related("project", "organization").filter(id=lead_id).first()
            if not lead or not get_accessible_projects(request.user).filter(id=lead.project_id).exists():
                raise PermissionDenied("Lead not found or inaccessible.")
            require_project_permission(request.user, lead.project, "compliance.manage")
            org = lead.organization
            proj = lead.project
        else:
            project_id = request.data.get("project_id")
            proj = get_accessible_projects(request.user).filter(id=project_id).first() if project_id else None
            if proj:
                require_project_permission(request.user, proj, "compliance.manage")
                org = proj.organization
            else:
                raise PermissionDenied("Valid lead_id or project_id is required.")

        entry = record_opt_out(
            organization=org,
            project=proj,
            lead=lead,
            phone=request.data.get("phone", ""),
            email=request.data.get("email", ""),
            channel=request.data.get("channel", "all"),
            reason=request.data.get("reason", "user_stop"),
            notes=request.data.get("notes", ""),
            actor=request.user,
            request=request,
        )
        return Response(SuppressionListSerializer(entry).data, status=status.HTTP_201_CREATED)


class CallConsentViewSet(viewsets.ModelViewSet):
    serializer_class = CallConsentSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["project", "lead", "consent_type", "granted"]

    def get_queryset(self):
        projects = get_accessible_projects(self.request.user)
        return CallConsent.objects.filter(project__in=projects)

    def perform_create(self, serializer):
        lead = serializer.validated_data["lead"]
        if not get_accessible_projects(self.request.user).filter(id=lead.project_id).exists():
            raise PermissionDenied("Lead is outside your permitted projects.")
        require_project_permission(self.request.user, lead.project, "compliance.manage")
        serializer.save(organization=lead.organization, project=lead.project)


class DataRetentionPolicyViewSet(viewsets.ModelViewSet):
    """Organization data retention & GDPR/DPDP anonymization enforcement."""

    serializer_class = DataRetentionPolicySerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["organization"]

    def get_queryset(self):
        orgs = get_accessible_organizations(self.request.user)
        return DataRetentionPolicy.objects.filter(organization__in=orgs).order_by("-updated_at")

    def perform_create(self, serializer):
        org = serializer.validated_data["organization"]
        if not get_accessible_organizations(self.request.user).filter(id=org.id).exists():
            raise PermissionDenied("Organization is outside your permitted scope.")
        require_org_permission(self.request.user, org, "compliance.manage")
        serializer.save()

    def perform_update(self, serializer):
        policy = self.get_object()
        require_org_permission(self.request.user, policy.organization, "compliance.manage")
        serializer.save()

    @action(detail=True, methods=["post"], url_path="enforce")
    def enforce(self, request, pk=None):
        policy = self.get_object()
        require_org_permission(request.user, policy.organization, "compliance.manage")
        dry_run = bool(request.data.get("dry_run", True))
        now = timezone.now()
        lead_cutoff = now - timedelta(days=policy.lead_retention_days)
        transcript_cutoff = now - timedelta(days=policy.transcript_retention_days)

        expired_leads = Lead.objects.filter(
            organization=policy.organization,
            status="lost",
            updated_at__lt=lead_cutoff,
        ).exclude(full_name="Redacted Lead")

        from apps.voice_calling.models import CallTranscript

        expired_transcripts = CallTranscript.objects.filter(
            call_record__organization=policy.organization,
            created_at__lt=transcript_cutoff,
        )

        lead_count = expired_leads.count() if policy.auto_anonymize_lost_leads else 0
        transcript_count = expired_transcripts.count()

        if not dry_run:
            if policy.auto_anonymize_lost_leads:
                expired_leads.update(
                    full_name="Redacted Lead",
                    email="",
                    normalized_email="",
                    phone="",
                    normalized_phone="",
                    notes="[Redacted by organization data retention policy]",
                    is_archived=True,
                )
            expired_transcripts.delete()
            policy.last_enforced_at = now
            policy.last_summary = {
                "anonymized_leads": lead_count,
                "deleted_transcripts": transcript_count,
                "executed_at": now.isoformat(),
            }
            policy.save(update_fields=["last_enforced_at", "last_summary", "updated_at"])
            record_audit_log(
                actor=request.user,
                organization=policy.organization,
                action="compliance.retention_enforced",
                entity_type="DataRetentionPolicy",
                entity_id=str(policy.id),
                request=request,
                metadata=policy.last_summary,
            )

        return Response(
            {
                "dry_run": dry_run,
                "eligible_leads_to_anonymize": lead_count,
                "eligible_transcripts_to_purge": transcript_count,
                "last_enforced_at": policy.last_enforced_at,
            }
        )
