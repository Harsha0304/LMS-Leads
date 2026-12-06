from django.db.models import Count
from django.utils import timezone
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.audit_logs.services import record_audit_log
from apps.roles_permissions.permissions import get_accessible_projects, require_project_permission
from .models import AutomationExecution, AutomationRule
from .serializers import AutomationExecutionSerializer, AutomationRuleSerializer
from .services import WORKFLOW_TEMPLATES, _run_execution_steps


class AutomationRuleViewSet(viewsets.ModelViewSet):
    serializer_class = AutomationRuleSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["project", "trigger_event", "is_active"]

    def get_queryset(self):
        projects = get_accessible_projects(self.request.user)
        return (
            AutomationRule.objects.select_related("project")
            .filter(project__in=projects)
            .annotate(execution_count=Count("executions", distinct=True))
            .order_by("priority", "name")
        )

    @action(detail=False, methods=["get"])
    def templates(self, request):
        return Response({"templates": WORKFLOW_TEMPLATES})

    def perform_create(self, serializer):
        project = serializer.validated_data["project"]
        require_project_permission(self.request.user, project, "automation.manage")
        serializer.save(organization=project.organization, created_by=self.request.user)

    def perform_update(self, serializer):
        instance = self.get_object()
        require_project_permission(self.request.user, instance.project, "automation.manage")
        serializer.save()

    @action(detail=True, methods=["post"])
    def pause(self, request, pk=None):
        rule = self.get_object()
        require_project_permission(request.user, rule.project, "automation.manage")
        rule.is_active = False
        rule.save(update_fields=["is_active", "updated_at"])
        return Response(AutomationRuleSerializer(rule).data)

    @action(detail=True, methods=["post"])
    def resume(self, request, pk=None):
        rule = self.get_object()
        require_project_permission(request.user, rule.project, "automation.manage")
        rule.is_active = True
        rule.save(update_fields=["is_active", "updated_at"])
        return Response(AutomationRuleSerializer(rule).data)


class AutomationExecutionViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = AutomationExecutionSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["project", "rule", "lead", "status"]

    def get_queryset(self):
        projects = get_accessible_projects(self.request.user)
        return AutomationExecution.objects.select_related("rule", "lead").filter(project__in=projects).order_by("-created_at")

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        execution = self.get_object()
        require_project_permission(request.user, execution.project, "automation.approve")
        if execution.status != "awaiting_approval":
            return Response({"detail": "Execution is not awaiting approval."}, status=400)
        execution.approved_by = request.user
        execution.approved_at = timezone.now()
        execution.approval_notes = str(request.data.get("notes") or "")
        execution.status = "running"
        execution.save(update_fields=["approved_by", "approved_at", "approval_notes", "status", "updated_at"])
        record_audit_log(
            actor=request.user,
            organization=execution.organization,
            project=execution.project,
            action="automation.approved",
            entity_type="AutomationExecution",
            entity_id=str(execution.id),
            request=request,
        )
        _run_execution_steps(execution)
        return Response(AutomationExecutionSerializer(execution).data)

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        execution = self.get_object()
        require_project_permission(request.user, execution.project, "automation.approve")
        execution.approved_by = request.user
        execution.approved_at = timezone.now()
        execution.approval_notes = str(request.data.get("notes") or "Rejected by reviewer")
        execution.status = "rejected"
        execution.save(update_fields=["approved_by", "approved_at", "approval_notes", "status", "updated_at"])
        record_audit_log(
            actor=request.user,
            organization=execution.organization,
            project=execution.project,
            action="automation.rejected",
            entity_type="AutomationExecution",
            entity_id=str(execution.id),
            request=request,
        )
        return Response(AutomationExecutionSerializer(execution).data)

    @action(detail=True, methods=["post"])
    def retry(self, request, pk=None):
        execution = self.get_object()
        require_project_permission(request.user, execution.project, "automation.manage")
        if execution.retry_count >= execution.max_retries:
            execution.max_retries += 1
        execution.retry_count += 1
        execution.status = "running"
        execution.save(update_fields=["retry_count", "max_retries", "status", "updated_at"])
        _run_execution_steps(execution)
        return Response(AutomationExecutionSerializer(execution).data)

    @action(detail=True, methods=["post"])
    def pause(self, request, pk=None):
        execution = self.get_object()
        require_project_permission(request.user, execution.project, "automation.manage")
        execution.status = "paused"
        execution.save(update_fields=["status", "updated_at"])
        return Response(AutomationExecutionSerializer(execution).data)

    @action(detail=True, methods=["post"])
    def resume(self, request, pk=None):
        execution = self.get_object()
        require_project_permission(request.user, execution.project, "automation.manage")
        execution.status = "running"
        execution.save(update_fields=["status", "updated_at"])
        _run_execution_steps(execution)
        return Response(AutomationExecutionSerializer(execution).data)
