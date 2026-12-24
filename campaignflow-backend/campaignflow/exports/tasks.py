from uuid import UUID

from celery import shared_task
from .constants import LEASE_SECONDS
from campaignflow.core.performance.limits import EXPORT_LIMITS, MAINTENANCE_LIMITS
from campaignflow.core.performance.leases import validate_nonrenewable_lease

validate_nonrenewable_lease(hard_limit=EXPORT_LIMITS.time_limit, lease_seconds=LEASE_SECONDS)

from .selectors import ExportSelector
from .services import ExportService, enqueue


@shared_task(acks_late=True, reject_on_worker_lost=True, **EXPORT_LIMITS.as_kwargs())
def generate_export_job(workspace_id, job_id):
    job = ExportService.run_queued(workspace_id=UUID(workspace_id), job_id=UUID(job_id))
    return {"job_id": str(job.pk), "status": job.status}


@shared_task(**MAINTENANCE_LIMITS.as_kwargs())
def recover_export_jobs():
    jobs = ExportSelector.pending(limit=100)
    for workspace_id, job_id in jobs:
        enqueue(workspace_id, job_id)
    return len(jobs)


@shared_task(**MAINTENANCE_LIMITS.as_kwargs())
def cleanup_expired_exports():
    return sum(ExportService.expire(workspace_id=workspace_id, job_id=job_id) for workspace_id, job_id in ExportSelector.expires(limit=100))
