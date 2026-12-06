from celery import shared_task
from django.utils import timezone
from apps.notifications.services import create_notification
from .models import FollowUpTask


@shared_task
def process_due_followup_reminders() -> int:
    """Send reminders for follow-ups whose reminder_at has arrived."""
    now = timezone.now()
    due_tasks = FollowUpTask.objects.select_related("assigned_to", "lead", "project", "organization").filter(
        status__in=["pending", "overdue"],
        reminder_sent=False,
        reminder_at__isnull=False,
        reminder_at__lte=now,
    )
    sent = 0
    for task in due_tasks:
        if task.assigned_to:
            create_notification(
                user=task.assigned_to,
                organization=task.organization,
                project=task.project,
                notification_type="followup_reminder",
                title=f"Follow-up Reminder: {task.lead.full_name}",
                message=f"'{task.title}' is due at {task.due_at.strftime('%Y-%m-%d %H:%M UTC')}.",
                entity_type="FollowUpTask",
                entity_id=str(task.id),
            )
        task.reminder_sent = True
        task.save(update_fields=["reminder_sent", "updated_at"])
        sent += 1
    return sent


@shared_task
def mark_overdue_followups() -> int:
    """Identify overdue pending follow-ups and notify owners."""
    now = timezone.now()
    overdue_tasks = FollowUpTask.objects.select_related("assigned_to", "lead", "project", "organization").filter(
        status="pending",
        due_at__lt=now,
    )
    count = 0
    for task in overdue_tasks:
        task.status = "overdue"
        if not task.overdue_notified and task.assigned_to:
            create_notification(
                user=task.assigned_to,
                organization=task.organization,
                project=task.project,
                notification_type="followup_overdue",
                title=f"Overdue Follow-up: {task.lead.full_name}",
                message=f"Follow-up '{task.title}' is overdue.",
                entity_type="FollowUpTask",
                entity_id=str(task.id),
            )
            task.overdue_notified = True
        task.save(update_fields=["status", "overdue_notified", "updated_at"])
        count += 1
    return count
