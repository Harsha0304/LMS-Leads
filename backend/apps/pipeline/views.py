from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.audit_logs.services import record_audit_log
from apps.roles_permissions.permissions import get_accessible_projects, require_project_permission
from .models import LeadStageHistory, PipelineStage
from .serializers import LeadStageHistorySerializer, PipelineStageSerializer


class PipelineStageViewSet(viewsets.ModelViewSet):
    serializer_class = PipelineStageSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["project", "is_active"]
    pagination_class = None

    def get_queryset(self):
        projects = get_accessible_projects(self.request.user)
        return PipelineStage.objects.filter(project__in=projects).order_by("order", "name")

    def perform_create(self, serializer):
        project = serializer.validated_data["project"]
        require_project_permission(self.request.user, project, "pipeline.configure")
        stage = serializer.save(organization=project.organization)
        record_audit_log(
            actor=self.request.user,
            organization=project.organization,
            project=project,
            action="pipeline.stage_created",
            entity_type="PipelineStage",
            entity_id=str(stage.id),
            request=self.request,
            metadata={"name": stage.name},
        )

    def perform_update(self, serializer):
        instance = self.get_object()
        require_project_permission(self.request.user, instance.project, "pipeline.configure")
        stage = serializer.save()
        record_audit_log(
            actor=self.request.user,
            organization=instance.organization,
            project=instance.project,
            action="pipeline.stage_updated",
            entity_type="PipelineStage",
            entity_id=str(stage.id),
            request=self.request,
        )

    @action(detail=False, methods=["post"], url_path="reorder")
    def reorder(self, request):
        project_id = request.data.get("project_id")
        ordered_ids = request.data.get("stage_ids", [])
        projects = get_accessible_projects(request.user)
        project = projects.filter(id=project_id).first()
        if not project:
            return Response({"detail": "Project not found."}, status=status.HTTP_404_NOT_FOUND)
        require_project_permission(request.user, project, "pipeline.configure")
        for idx, stage_id in enumerate(ordered_ids, start=1):
            PipelineStage.objects.filter(id=stage_id, project=project).update(order=idx)
        return Response({"status": "reordered"})


class LeadStageHistoryViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = LeadStageHistorySerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["lead", "project"]

    def get_queryset(self):
        projects = get_accessible_projects(self.request.user)
        return LeadStageHistory.objects.select_related("from_stage", "to_stage", "changed_by").filter(
            project__in=projects
        )
