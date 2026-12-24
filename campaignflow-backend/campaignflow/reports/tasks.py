from celery import shared_task
from .services import ReportScheduleService
from .jobs import ReportJobService


@shared_task(ignore_result=True)
def process_report_runs():
    return ReportJobService.process()


@shared_task(ignore_result=True)
def process_report_schedules():
    return ReportScheduleService.process_due()


@shared_task(ignore_result=True)
def expire_report_files():
    return ReportJobService.expire_files()
