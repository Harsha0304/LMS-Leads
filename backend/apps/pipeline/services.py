from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.audit_logs.services import record_audit_log
from .models import LeadStageHistory, PipelineStage

DEFAULT_STAGES = [
    {"name": "New", "code": "new", "color": "#3b82f6", "order": 1, "is_default": True},
    {"name": "Contacted", "code": "contacted", "color": "#06b6d4", "order": 2},
    {"name": "Interested", "code": "interested", "color": "#8b5cf6", "order": 3},
    {"name": "Qualified", "code": "qualified", "color": "#6366f1", "order": 4},
    {"name": "Meeting Scheduled", "code": "meeting_scheduled", "color": "#f59e0b", "order": 5},
    {"name": "Proposal Sent", "code": "proposal_sent", "color": "#ec4899", "order": 6},
    {"name": "Negotiation", "code": "negotiation", "color": "#f97316", "order": 7},
    {"name": "Won", "code": "won", "color": "#10b981", "order": 8, "is_won": True},
    {"name": "Lost", "code": "lost", "color": "#ef4444", "order": 9, "is_lost": True},
]


def seed_default_pipeline_stages(project) -> list[PipelineStage]:
    created = []
    for stage in DEFAULT_STAGES:
        obj, _ = PipelineStage.objects.get_or_create(
            project=project,
            code=stage["code"],
            defaults={
                "organization": project.organization,
                "name": stage["name"],
                "color": stage["color"],
                "order": stage["order"],
                "is_default": stage.get("is_default", False),
                "is_won": stage.get("is_won", False),
                "is_lost": stage.get("is_lost", False),
                "is_active": True,
            },
        )
        created.append(obj)
    return created


@transaction.atomic
def move_lead_to_stage(*, lead, to_stage: PipelineStage, user, note: str = "", lost_reason: str = "", request=None):
    """Validate and execute a pipeline stage transition with history & audit logging."""
    if to_stage.project_id != lead.project_id:
        raise ValidationError({"stage_id": "Target stage does not belong to the lead's project."})
    if not to_stage.is_active:
        raise ValidationError({"stage_id": "Target stage is inactive."})

    from_stage = lead.stage
    if from_stage and from_stage.id == to_stage.id:
        return lead

    if from_stage and from_stage.allowed_next_stage_codes:
        if to_stage.code not in from_stage.allowed_next_stage_codes:
            raise ValidationError(
                {"stage_id": f"Transition from '{from_stage.name}' to '{to_stage.name}' is not allowed."}
            )

    now = timezone.now()
    lead.stage = to_stage
    lead.stage_entered_at = now

    if to_stage.is_won:
        lead.status = "won"
        lead.won_at = now
        lead.lost_at = None
        lead.lost_reason = ""
    elif to_stage.is_lost:
        lead.status = "lost"
        lead.lost_at = now
        lead.won_at = None
        if lost_reason:
            lead.lost_reason = lost_reason
    elif to_stage.code == "qualified":
        lead.status = "qualified"
    elif to_stage.code == "new":
        lead.status = "new"
    else:
        lead.status = "in_progress"

    lead.save(
        update_fields=[
            "stage",
            "stage_entered_at",
            "status",
            "won_at",
            "lost_at",
            "lost_reason",
            "updated_at",
        ]
    )

    LeadStageHistory.objects.create(
        organization=lead.organization,
        project=lead.project,
        lead=lead,
        from_stage=from_stage,
        to_stage=to_stage,
        changed_by=user,
        note=note,
    )

    record_audit_log(
        actor=user,
        organization=lead.organization,
        project=lead.project,
        action="lead.stage_moved",
        entity_type="Lead",
        entity_id=str(lead.id),
        request=request,
        metadata={
            "from_stage": from_stage.name if from_stage else None,
            "to_stage": to_stage.name,
            "note": note,
        },
    )
    return lead
