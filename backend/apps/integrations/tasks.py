from celery import shared_task
from .adapters import process_webhook_event
from .models import WebhookEvent


@shared_task
def retry_pending_webhook_events() -> int:
    """Retry failed webhook events that have remaining retry attempts."""
    events = WebhookEvent.objects.select_related("connection", "project", "organization").filter(
        status="failed"
    )
    retried = 0
    for event in events:
        if event.retry_count < event.max_retries:
            event.retry_count += 1
            event.status = "retrying"
            event.save(update_fields=["retry_count", "status", "updated_at"])
            process_webhook_event(event)
            retried += 1
    return retried
