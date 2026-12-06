from datetime import timedelta
from django.db.models import Q
from django.utils import timezone
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.assignment.services import validate_eligible_owner
from apps.roles_permissions.permissions import (
    can_view_all_project_leads,
    get_accessible_projects,
    is_platform_admin,
    require_project_permission,
)
from .models import FollowUpTask
from .serializers import FollowUpTaskSerializer


def _sync_lead_next_followup(lead) -> None:
    next_task = (
        FollowUpTask.objects.filter(lead=lead, status__in=["pending", "overdue"])
        .order_by("due_at")
        .first()
    )
    lead.next_followup_at = next_task.due_at if next_task else None
    lead.save(update_fields=["next_followup_at", "updated_at"])


class FollowUpTaskViewSet(viewsets.ModelViewSet):
    serializer_class = FollowUpTaskSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["project", "lead", "assigned_to", "status"]
    search_fields = ["title", "description", "lead__full_name"]
    ordering_fields = ["due_at", "created_at", "status"]

    def get_queryset(self):
        user = self.request.user
        projects = get_accessible_projects(user)
        qs = FollowUpTask.objects.select_related("lead", "assigned_to", "project").filter(
            project__in=projects
        )
        if not is_platform_admin(user):
            # Restrict executives to own followups or own leads
            view_all_ids = [p.id for p in projects if can_view_all_project_leads(user, p)]
            own_ids = [p.id for p in projects if p.id not in view_all_ids]
            q = Q()
            if view_all_ids:
                q |= Q(project_id__in=view_all_ids)
            if own_ids:
                q |= Q(project_id__in=own_ids) & (Q(assigned_to=user) | Q(lead__owner=user))
            qs = qs.filter(q)

        view_filter = self.request.query_params.get("view")
        now = timezone.now()
        today = now.date()
        if view_filter == "my":
            qs = qs.filter(assigned_to=user, status__in=["pending", "overdue"])
        elif view_filter == "due_today":
            qs = qs.filter(due_at__date=today, status__in=["pending", "overdue"])
        elif view_filter == "overdue":
            qs = qs.filter(Q(status="overdue") | Q(status="pending", due_at__lt=now))
        elif view_filter == "upcoming":
            qs = qs.filter(status="pending", due_at__gte=now)
        elif view_filter == "completed":
            qs = qs.filter(status="completed")
        return qs

    def perform_create(self, serializer):
        lead = serializer.validated_data["lead"]
        if not get_accessible_projects(self.request.user).filter(id=lead.project_id).exists():
            raise PermissionDenied("Lead is outside your permitted projects.")
        require_project_permission(self.request.user, lead.project, "followup.manage")
        assigned_to = serializer.validated_data.get("assigned_to") or lead.owner or self.request.user
        validate_eligible_owner(lead.project, assigned_to)
        due_at = serializer.validated_data["due_at"]
        reminder_at = serializer.validated_data.get("reminder_at") or (due_at - timedelta(minutes=30))
        task = serializer.save(
            organization=lead.organization,
            project=lead.project,
            assigned_to=assigned_to,
            created_by=self.request.user,
            reminder_at=reminder_at,
        )
        _sync_lead_next_followup(lead)
        return task

    @action(detail=True, methods=["post"])
    def complete(self, request, pk=None):
        task = self.get_object()
        require_project_permission(request.user, task.project, "followup.manage")
        task.status = "completed"
        task.outcome = request.data.get("outcome", "")
        task.completed_at = timezone.now()
        task.save(update_fields=["status", "outcome", "completed_at", "updated_at"])
        _sync_lead_next_followup(task.lead)
        return Response(FollowUpTaskSerializer(task).data)

    @action(detail=True, methods=["post"])
    def reschedule(self, request, pk=None):
        task = self.get_object()
        require_project_permission(request.user, task.project, "followup.manage")
        due_at = request.data.get("due_at")
        if not due_at:
            raise ValidationError({"due_at": "New due_at timestamp is required."})
        serializer = FollowUpTaskSerializer(
            task,
            data={"due_at": due_at, "reminder_at": request.data.get("reminder_at")},
            partial=True,
        )
        serializer.is_valid(raise_exception=True)
        updated = serializer.save(status="pending", reminder_sent=False, overdue_notified=False)
        _sync_lead_next_followup(task.lead)
        return Response(FollowUpTaskSerializer(updated).data)

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        task = self.get_object()
        require_project_permission(request.user, task.project, "followup.manage")
        task.status = "cancelled"
        task.outcome = request.data.get("outcome", "Cancelled")
        task.save(update_fields=["status", "outcome", "updated_at"])
        _sync_lead_next_followup(task.lead)
        return Response(FollowUpTaskSerializer(task).data)
