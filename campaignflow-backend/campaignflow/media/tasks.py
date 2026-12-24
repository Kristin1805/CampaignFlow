from celery import shared_task
from .constants import PREVIEW_LEASE_SECONDS
from campaignflow.core.performance.limits import MEDIA_LIMITS
from campaignflow.core.performance.leases import validate_nonrenewable_lease

validate_nonrenewable_lease(hard_limit=MEDIA_LIMITS.time_limit, lease_seconds=PREVIEW_LEASE_SECONDS)

from .preview_services import process_preview


@shared_task(ignore_result=True, **MEDIA_LIMITS.as_kwargs())
def generate_media_preview(blob_id):
    return process_preview(blob_id)
