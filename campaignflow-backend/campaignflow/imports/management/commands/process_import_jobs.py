from django.core.management.base import BaseCommand
from campaignflow.imports.selectors import ImportSelector
from campaignflow.imports.services import ImportService


class Command(BaseCommand):
    help = "Execute pending import jobs, including jobs not delivered by the broker."

    def add_arguments(self, parser):
        parser.add_argument("--limit", type=int, default=20)

    def handle(self, *args, **options):
        for workspace_id, job_id in ImportSelector.queued(max(1, min(options["limit"], 100))):
            result = ImportService.run_queued(workspace_id=workspace_id, job_id=job_id)
            self.stdout.write(f"{job_id}: {result.status}")
