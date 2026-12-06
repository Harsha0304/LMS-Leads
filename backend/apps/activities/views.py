from rest_framework import viewsets
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated

from apps.audit_logs.services import record_audit_log
from apps.roles_permissions.permissions import (
    can_view_all_project_leads,
    get_accessible_projects,
    require_project_permission,
)
from .models import Activity
from .serializers import ActivitySerializer


class ActivityViewSet(viewsets.ModelViewSet):
    serializer_class = ActivitySerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["lead", "project", "activity_type", "actor"]
    ordering_fields = ["occurred_at", "created_at"]

    def get_queryset(self):
        projects = get_accessible_projects(self.request.user)
        qs = Activity.objects.select_related("actor", "lead").filter(project__in=projects)
        return qs

    def perform_create(self, serializer):
        lead = serializer.validated_data["lead"]
        if not get_accessible_projects(self.request.user).filter(id=lead.project_id).exists():
            raise PermissionDenied("Lead is outside your permitted projects.")
        require_project_permission(self.request.user, lead.project, "activity.create")
        if not can_view_all_project_leads(self.request.user, lead.project) and lead.owner_id != self.request.user.id:
            raise PermissionDenied("You can only log activities for leads assigned to you.")
        activity = serializer.save(
            organization=lead.organization,
            project=lead.project,
            actor=self.request.user,
        )
        from django.utils import timezone
        now = timezone.now()
        updates = {"last_activity_at": now}
        if lead.first_response_at is None and activity.activity_type in ("call", "email", "meeting", "whatsapp"):
            updates["first_response_at"] = activity.occurred_at or now
        lead.__class__.objects.filter(pk=lead.pk).update(**updates)
        record_audit_log(
            actor=self.request.user,
            organization=lead.organization,
            project=lead.project,
            action="activity.created",
            entity_type="Activity",
            entity_id=str(activity.id),
            request=self.request,
            metadata={"lead_id": str(lead.id), "type": activity.activity_type},
        )
