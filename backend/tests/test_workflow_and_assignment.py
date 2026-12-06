from datetime import timedelta
import pytest
from django.utils import timezone

from apps.followups.models import FollowUpTask
from apps.followups.tasks import mark_overdue_followups, process_due_followup_reminders
from apps.leads.services import create_lead_record
from apps.memberships.models import ProjectMembership
from apps.notifications.models import Notification
from apps.pipeline.models import LeadStageHistory, PipelineStage


@pytest.mark.django_db
class TestWorkflowAssignmentAndFollowups:
    def test_round_robin_skips_inactive_and_unavailable_users(
        self, project_a1, org_a_admin, org_a_manager, org_a_exec1, org_a_exec2
    ):
        # Mark manager unavailable so round robin rotates only between exec1 & exec2
        ProjectMembership.objects.filter(project=project_a1, user=org_a_manager).update(
            is_available_for_assignment=False
        )
        owners = []
        for idx in range(4):
            lead = create_lead_record(
                project=project_a1,
                validated_data={"full_name": f"RR Lead {idx}", "phone": f"+91980000100{idx}"},
                actor=org_a_admin,
                auto_assign=True,
            )
            owners.append(lead.owner_id)

        assert set(owners) == {org_a_exec1.id, org_a_exec2.id}
        assert owners[0] != owners[1]
        assert owners[0] == owners[2]

        # Deactivate exec2 -> all subsequent auto-assignments go to exec1
        org_a_exec2.is_active = False
        org_a_exec2.save()
        lead_after = create_lead_record(
            project=project_a1,
            validated_data={"full_name": "RR Lead Active Only", "phone": "+919800001099"},
            actor=org_a_admin,
            auto_assign=True,
        )
        assert lead_after.owner_id == org_a_exec1.id

    def test_pipeline_stage_transitions_and_activities_and_followups(
        self, api_client, org_a_exec1, org_a_admin, project_a1
    ):
        lead = create_lead_record(
            project=project_a1,
            validated_data={"full_name": "Pipeline Prospect", "phone": "+919700001122", "owner": org_a_exec1},
            actor=org_a_admin,
        )
        won_stage = PipelineStage.objects.get(project=project_a1, code="won")
        contacted_stage = PipelineStage.objects.get(project=project_a1, code="contacted")

        # Restrict transitions from 'new' so moving directly to 'won' is rejected
        new_stage = lead.stage
        new_stage.allowed_next_stage_codes = ["contacted"]
        new_stage.save()

        api_client.force_authenticate(user=org_a_exec1)

        bad_move = api_client.post(
            f"/api/v1/leads/{lead.id}/move-stage/",
            {"stage_id": str(won_stage.id)},
            format="json",
        )
        assert bad_move.status_code == 400

        ok_move = api_client.post(
            f"/api/v1/leads/{lead.id}/move-stage/",
            {"stage_id": str(contacted_stage.id), "note": "Called prospect"},
            format="json",
        )
        assert ok_move.status_code == 200
        assert ok_move.data["stage_name"] == "Contacted"
        assert LeadStageHistory.objects.filter(lead=lead).count() == 2

        # Log call activity
        act = api_client.post(
            "/api/v1/activities/",
            {
                "lead": str(lead.id),
                "activity_type": "call",
                "subject": "Initial Discovery Call",
                "duration_minutes": 12,
                "outcome": "Demo scheduled",
            },
            format="json",
        )
        assert act.status_code == 201

        # Create overdue follow-up and test Celery tasks
        past_due = timezone.now() - timedelta(hours=2)
        fu = api_client.post(
            "/api/v1/followups/",
            {
                "lead": str(lead.id),
                "title": "Send pricing proposal",
                "due_at": past_due.isoformat(),
                "reminder_at": (past_due - timedelta(minutes=15)).isoformat(),
            },
            format="json",
        )
        assert fu.status_code == 201

        assert process_due_followup_reminders() >= 1
        assert mark_overdue_followups() >= 1

        task = FollowUpTask.objects.get(id=fu.data["id"])
        assert task.status == "overdue"
        assert task.reminder_sent is True
        assert Notification.objects.filter(user=org_a_exec1, notification_type="followup_overdue").exists()

        # Complete follow-up
        comp = api_client.post(
            f"/api/v1/followups/{task.id}/complete/",
            {"outcome": "Proposal emailed"},
            format="json",
        )
        assert comp.status_code == 200
        assert comp.data["status"] == "completed"
