from celery import shared_task
from campaignflow.core.performance.limits import IMPORT_LIMITS

from .services import ImportService


@shared_task(ignore_result=True, **IMPORT_LIMITS.as_kwargs())
def execute_import_job(workspace_id, job_id):
    from uuid import UUID
    return ImportService.run_queued(workspace_id=UUID(workspace_id), job_id=UUID(job_id)).status
