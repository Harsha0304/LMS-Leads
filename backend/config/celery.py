import os
from celery import Celery
from celery.schedules import crontab

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.dev")

app = Celery("bizentrix_lms")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()

app.conf.beat_schedule = {
    "process-followup-reminders-every-minute": {
        "task": "apps.followups.tasks.process_due_followup_reminders",
        "schedule": crontab(minute="*"),
    },
    "mark-overdue-followups-every-5-minutes": {
        "task": "apps.followups.tasks.mark_overdue_followups",
        "schedule": crontab(minute="*/5"),
    },
    "retry-failed-webhooks-every-10-minutes": {
        "task": "apps.integrations.tasks.retry_pending_webhook_events",
        "schedule": crontab(minute="*/10"),
    },
    "retry-failed-whatsapp-messages-every-5-minutes": {
        "task": "apps.whatsapp.tasks.retry_failed_whatsapp_messages",
        "schedule": crontab(minute="*/5"),
    },
    "retry-failed-automation-executions-every-10-minutes": {
        "task": "apps.automation.tasks.retry_failed_automation_executions",
        "schedule": crontab(minute="*/10"),
    },
}
