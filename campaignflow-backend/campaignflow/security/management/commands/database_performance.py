import json

from django.core.management.base import BaseCommand
from campaignflow.core.performance.diagnostics import get_database_statistics


class Command(BaseCommand):
    help = "Display PostgreSQL database performance statistics."

    def add_arguments(self, parser):
        parser.add_argument("--database", default="default")

    def handle(self, *args, **options):
        statistics = get_database_statistics(using=options["database"])
        self.stdout.write(json.dumps(statistics, indent=2, default=str))
