from celery import shared_task
from .models import AutomationExecution
from .services import _run_execution_steps


@shared_task
def retry_failed_automation_executions() -> int:
    failed = AutomationExecution.objects.select_related("rule", "lead").filter(status="failed")
    count = 0
    for ex in failed:
        if ex.retry_count < ex.max_retries and ex.rule.is_active:
            ex.retry_count += 1
            ex.status = "running"
            ex.save(update_fields=["retry_count", "status", "updated_at"])
            _run_execution_steps(ex)
            count += 1
    return count
