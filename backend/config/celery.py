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
}
