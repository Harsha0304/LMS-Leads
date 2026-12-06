from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.roles_permissions.permissions import get_accessible_projects, require_project_permission
from .services import build_sales_intelligence


class IntelligenceOverviewView(APIView):
    """Unified SalesOS intelligence: SLA, leakage, recovery, forecast, ROI, objections & call QA."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        org_id = request.query_params.get("organization_id")
        project_id = request.query_params.get("project_id")
        bypass_cache = request.query_params.get("refresh") in ("1", "true")

        projects = get_accessible_projects(request.user, organization_id=org_id)
        if project_id:
            projects = projects.filter(id=project_id)
            if not projects.exists():
                raise PermissionDenied("Project not found or outside your permitted organizations.")

        project_list = list(projects)
        for p in project_list:
            require_project_permission(request.user, p, "intelligence.view")

        payload = build_sales_intelligence(
            user=request.user,
            projects=project_list,
            organization_id=org_id,
            project_id=project_id,
            bypass_cache=bypass_cache,
        )
        return Response(payload)
