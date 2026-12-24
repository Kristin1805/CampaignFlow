from django.core.management.base import BaseCommand
from campaignflow.reports.jobs import ReportJobService
from campaignflow.reports.services import ReportScheduleService


class Command(BaseCommand):
    help = "Process due report schedules, queued reports and expired files once."

    def handle(self, *args, **options):
        scheduled = ReportScheduleService.process_due()
        generated = ReportJobService.process()
        expired = ReportJobService.expire_files()
        self.stdout.write(f"Schedule slots: {scheduled}; jobs: {generated}; files removed: {expired}")
