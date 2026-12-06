from django.db import transaction
from rest_framework.exceptions import ValidationError

from apps.audit_logs.services import record_audit_log
from apps.memberships.models import OrganizationMembership, ProjectMembership
from apps.notifications.services import create_notification
from apps.projects.models import Project
from apps.roles_permissions.constants import (
    ROLE_ORGANIZATION_ADMIN,
    ROLE_PROJECT_ADMIN,
    ROLE_SALES_EXECUTIVE,
    ROLE_SALES_MANAGER,
)
from .models import AssignmentHistory

ASSIGNABLE_ROLE_CODES = {
    ROLE_SALES_EXECUTIVE,
    ROLE_SALES_MANAGER,
    ROLE_PROJECT_ADMIN,
    ROLE_ORGANIZATION_ADMIN,
}


def validate_eligible_owner(project: Project, user) -> None:
    """Verify the target owner is active and authorized in the lead's organization and project."""
    if not user or not user.is_active:
        raise ValidationError({"owner": "Target owner user is inactive or does not exist."})

    org_mem = OrganizationMembership.objects.select_related("role").filter(
        user=user, organization=project.organization, is_active=True
    ).first()
    if not org_mem:
        raise ValidationError({"owner": "Target owner does not belong to this organization."})

    if org_mem.role.code == ROLE_ORGANIZATION_ADMIN:
        return

    proj_mem = ProjectMembership.objects.select_related("role").filter(
        user=user, project=project, is_active=True
    ).first()
    if not proj_mem:
        raise ValidationError({"owner": "Target owner is not an active member of this project."})
    if proj_mem.role.code not in ASSIGNABLE_ROLE_CODES:
        raise ValidationError({"owner": "Target user's role cannot own leads in this project."})


@transaction.atomic
def assign_lead(*, lead, new_owner, assigned_by=None, assignment_type: str = "manual", reason: str = "", request=None):
    """Assign or reassign a lead and emit history, notification, and audit log."""
    if new_owner is not None:
        validate_eligible_owner(lead.project, new_owner)

    prev_owner = lead.owner
    if prev_owner and new_owner and prev_owner.id == new_owner.id:
        return lead

    effective_type = assignment_type
    if prev_owner is not None and new_owner is not None and assignment_type == "manual":
        effective_type = "reassigned"
    elif new_owner is None:
        effective_type = "unassigned"

    lead.owner = new_owner
    lead.save(update_fields=["owner", "updated_at"])

    AssignmentHistory.objects.create(
        organization=lead.organization,
        project=lead.project,
        lead=lead,
        previous_owner=prev_owner,
        new_owner=new_owner,
        assigned_by=assigned_by,
        assignment_type=effective_type,
        reason=reason,
    )

    if new_owner:
        notif_type = "lead_reassigned" if prev_owner else "lead_assigned"
        create_notification(
            user=new_owner,
            organization=lead.organization,
            project=lead.project,
            notification_type=notif_type,
            title=f"Lead {'Reassigned' if prev_owner else 'Assigned'}: {lead.full_name}",
            message=f"{lead.full_name} in project {lead.project.name} has been assigned to you.",
            entity_type="Lead",
            entity_id=str(lead.id),
        )

    record_audit_log(
        actor=assigned_by,
        organization=lead.organization,
        project=lead.project,
        action="lead.assigned",
        entity_type="Lead",
        entity_id=str(lead.id),
        request=request,
        metadata={
            "previous_owner_id": str(prev_owner.id) if prev_owner else None,
            "new_owner_id": str(new_owner.id) if new_owner else None,
            "assignment_type": effective_type,
            "reason": reason,
        },
    )
    return lead


@transaction.atomic
def auto_assign_lead(*, lead, actor=None, request=None):
    """Execute project-configured automatic lead assignment safely under row lock."""
    project = Project.objects.select_for_update().get(id=lead.project_id)

    if project.assignment_mode == Project.ASSIGNMENT_MANUAL:
        return lead

    if project.assignment_mode == Project.ASSIGNMENT_AUTO_DEFAULT and project.default_assignee:
        try:
            validate_eligible_owner(project, project.default_assignee)
            return assign_lead(
                lead=lead,
                new_owner=project.default_assignee,
                assigned_by=actor,
                assignment_type="auto_default",
                reason="Auto-assigned to project default owner",
                request=request,
            )
        except ValidationError:
            return lead

    if project.assignment_mode == Project.ASSIGNMENT_ROUND_ROBIN:
        eligible_memberships = list(
            ProjectMembership.objects.select_related("user", "role")
            .filter(
                project=project,
                is_active=True,
                is_available_for_assignment=True,
                user__is_active=True,
                user__organization_memberships__organization=project.organization,
                user__organization_memberships__is_active=True,
                role__code__in=[ROLE_SALES_EXECUTIVE, ROLE_SALES_MANAGER, ROLE_PROJECT_ADMIN],
            )
            .distinct()
            .order_by("user_id")
        )
        if not eligible_memberships:
            return lead

        user_ids = [m.user_id for m in eligible_memberships]
        if project.last_round_robin_user_id in user_ids:
            idx = (user_ids.index(project.last_round_robin_user_id) + 1) % len(eligible_memberships)
        else:
            idx = 0

        chosen = eligible_memberships[idx].user
        project.last_round_robin_user = chosen
        project.save(update_fields=["last_round_robin_user", "updated_at"])

        return assign_lead(
            lead=lead,
            new_owner=chosen,
            assigned_by=actor,
            assignment_type="round_robin",
            reason="Assigned via project round-robin queue",
            request=request,
        )

    return lead
