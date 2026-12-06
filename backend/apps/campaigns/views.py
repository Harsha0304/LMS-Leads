from django.db.models import Count, Q
from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated

from apps.audit_logs.services import record_audit_log
from apps.roles_permissions.permissions import get_accessible_projects, require_project_permission
from .models import Campaign, CampaignMetric
from .serializers import CampaignMetricSerializer, CampaignSerializer


class CampaignViewSet(viewsets.ModelViewSet):
    serializer_class = CampaignSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["project", "status", "channel", "lead_source"]
    search_fields = ["name", "code", "utm_campaign"]
    ordering_fields = ["created_at", "name", "budget", "spend"]

    def get_queryset(self):
        projects = get_accessible_projects(self.request.user)
        return (
            Campaign.objects.select_related("lead_source", "project")
            .filter(project__in=projects)
            .annotate(
                lead_count=Count("leads", filter=Q(leads__is_archived=False), distinct=True),
                converted_count=Count(
                    "leads",
                    filter=Q(leads__is_archived=False, leads__status="won"),
                    distinct=True,
                ),
            )
            .order_by("-created_at")
        )

    def perform_create(self, serializer):
        project = serializer.validated_data["project"]
        require_project_permission(self.request.user, project, "campaign.manage")
        campaign = serializer.save(organization=project.organization)
        record_audit_log(
            actor=self.request.user,
            organization=project.organization,
            project=project,
            action="campaign.created",
            entity_type="Campaign",
            entity_id=str(campaign.id),
            request=self.request,
            metadata={"name": campaign.name, "code": campaign.code},
        )

    def perform_update(self, serializer):
        instance = self.get_object()
        require_project_permission(self.request.user, instance.project, "campaign.manage")
        campaign = serializer.save()
        record_audit_log(
            actor=self.request.user,
            organization=instance.organization,
            project=instance.project,
            action="campaign.updated",
            entity_type="Campaign",
            entity_id=str(campaign.id),
            request=self.request,
        )


class CampaignMetricViewSet(viewsets.ModelViewSet):
    serializer_class = CampaignMetricSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["campaign"]

    def get_queryset(self):
        projects = get_accessible_projects(self.request.user)
        return CampaignMetric.objects.filter(campaign__project__in=projects)

    def perform_create(self, serializer):
        campaign = serializer.validated_data["campaign"]
        require_project_permission(self.request.user, campaign.project, "campaign.manage")
        serializer.save()
