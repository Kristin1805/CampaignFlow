from celery import shared_task
from .constants import LEASE_SECONDS
from campaignflow.core.performance.limits import REPORT_LIMITS, MAINTENANCE_LIMITS
from campaignflow.core.performance.leases import validate_nonrenewable_lease

validate_nonrenewable_lease(hard_limit=REPORT_LIMITS.time_limit, lease_seconds=LEASE_SECONDS)

from campaignflow.core.performance.monitoring import monitor_operation

from .services import ReportScheduleService
from .jobs import ReportJobService


@shared_task(ignore_result=True, **REPORT_LIMITS.as_kwargs())
@monitor_operation("reports.process_runs")
def process_report_runs():
    return ReportJobService.process()


@shared_task(ignore_result=True, **MAINTENANCE_LIMITS.as_kwargs())
@monitor_operation("reports.process_schedules")
def process_report_schedules():
    return ReportScheduleService.process_due()


@shared_task(ignore_result=True, **MAINTENANCE_LIMITS.as_kwargs())
@monitor_operation("reports.expire_files")
def expire_report_files():
    return ReportJobService.expire_files()
