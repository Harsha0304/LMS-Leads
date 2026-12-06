from django.db.models import Count, Q
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.audit_logs.services import record_audit_log
from .playbooks import apply_industry_playbook, list_playbooks_summary
from apps.lead_sources.services import seed_default_lead_sources
from apps.memberships.models import ProjectMembership
from apps.pipeline.services import seed_default_pipeline_stages
from apps.roles_permissions.constants import ROLE_PROJECT_ADMIN
from apps.roles_permissions.models import Role
from apps.roles_permissions.permissions import (
    get_accessible_projects,
    require_org_permission,
    require_project_permission,
)
from .serializers import ProjectSerializer, ProjectSettingsSerializer


class ProjectViewSet(viewsets.ModelViewSet):
    """Manage configurable projects within an organization."""

    serializer_class = ProjectSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["organization", "is_active"]
    search_fields = ["name", "code", "description"]
    ordering_fields = ["name", "created_at"]

    def get_queryset(self):
        org_id = self.request.query_params.get("organization_id") or self.request.query_params.get("organization")
        return (
            get_accessible_projects(self.request.user, organization_id=org_id)
            .annotate(lead_count=Count("leads", filter=Q(leads__is_archived=False), distinct=True))
            .order_by("name")
        )

    def perform_create(self, serializer):
        org = serializer.validated_data["organization"]
        require_org_permission(self.request.user, org, "project.manage")
        project = serializer.save(created_by=self.request.user)

        # Grant creator project admin membership if not platform admin
        proj_admin_role = Role.objects.filter(code=ROLE_PROJECT_ADMIN).first()
        if proj_admin_role:
            ProjectMembership.objects.get_or_create(
                user=self.request.user,
                project=project,
                defaults={"role": proj_admin_role},
            )

        # Automatically provision default pipeline stages and lead sources
        seed_default_pipeline_stages(project)
        seed_default_lead_sources(project)

        record_audit_log(
            actor=self.request.user,
            organization=org,
            project=project,
            action="project.created",
            entity_type="Project",
            entity_id=str(project.id),
            request=self.request,
            metadata={"name": project.name, "code": project.code},
        )

    def perform_update(self, serializer):
        project = self.get_object()
        require_project_permission(self.request.user, project, "project.configure")
        updated = serializer.save()
        record_audit_log(
            actor=self.request.user,
            organization=updated.organization,
            project=updated,
            action="project.updated",
            entity_type="Project",
            entity_id=str(updated.id),
            request=self.request,
        )

    @action(detail=True, methods=["patch"], url_path="settings")
    def update_settings(self, request, pk=None):
        project = self.get_object()
        require_project_permission(request.user, project, "project.configure")
        serializer = ProjectSettingsSerializer(project, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        record_audit_log(
            actor=request.user,
            organization=project.organization,
            project=project,
            action="project.settings_updated",
            entity_type="Project",
            entity_id=str(project.id),
            request=request,
        )
        return Response(ProjectSerializer(project).data)

    @action(detail=True, methods=["post"], url_path="access")
    def record_access(self, request, pk=None):
        project = self.get_object()
        membership = ProjectMembership.objects.filter(user=request.user, project=project, is_active=True).first()
        if membership:
            membership.last_accessed_at = timezone.now()
            membership.save(update_fields=["last_accessed_at"])
        return Response({"status": "ok"}, status=status.HTTP_200_OK)

    @action(detail=False, methods=["get"], url_path="playbooks")
    def list_playbooks(self, request):
        return Response({"playbooks": list_playbooks_summary()})

    @action(detail=True, methods=["post"], url_path="apply-playbook")
    def install_playbook(self, request, pk=None):
        project = self.get_object()
        require_project_permission(request.user, project, "project.configure")
        code = str(request.data.get("playbook_code") or "").strip()
        try:
            summary = apply_industry_playbook(project=project, playbook_code=code, actor=request.user)
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        record_audit_log(
            actor=request.user,
            organization=project.organization,
            project=project,
            action="project.playbook_applied",
            entity_type="Project",
            entity_id=str(project.id),
            request=request,
            metadata=summary,
        )
        return Response(summary, status=status.HTTP_200_OK)
