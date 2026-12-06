from celery import shared_task
from django.contrib.auth import get_user_model
from .models import CSVImportJob
from .services import process_csv_import_job

User = get_user_model()


@shared_task
def process_csv_import_task(job_id: str, actor_id: str | None = None, skip_duplicates: bool = False):
    job = CSVImportJob.objects.select_related("project", "organization").get(id=job_id)
    actor = User.objects.filter(id=actor_id).first() if actor_id else None
    process_csv_import_job(job, actor=actor, skip_duplicates=skip_duplicates)
    return {
        "job_id": str(job.id),
        "created": job.created_count,
        "duplicates": job.duplicate_count,
        "failed": job.failed_count,
    }
