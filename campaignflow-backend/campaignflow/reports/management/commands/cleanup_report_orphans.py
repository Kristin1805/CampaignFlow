import re
from datetime import timedelta
from uuid import UUID
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone
from campaignflow.media.storage import private_storage
from campaignflow.reports.models import ReportRun
from campaignflow.reports.services import lock_workspace
from django.db import transaction


SAFE = re.compile(r"[0-9a-f-]{36}_[0-9a-f-]{36}(?:_[A-Za-z0-9]+)?\.(?:pdf|csv|xlsx)\Z")


class Command(BaseCommand):
    help = "Find abandoned report files older than seven days. Dry run by default."

    def add_arguments(self, parser):
        parser.add_argument("--workspace-id", required=True, type=UUID)
        parser.add_argument("--days", type=int, default=7)
        parser.add_argument("--delete", action="store_true")

    @transaction.atomic
    def handle(self, *args, **options):
        if options["days"] < 7:
            raise CommandError("Minimum orphan retention is seven days.")
        workspace = lock_workspace(options["workspace_id"])
        prefix = f"{workspace.pk}/reports"
        storage = private_storage()
        cutoff = timezone.now()-timedelta(days=options["days"])
        try:
            _, names = storage.listdir(prefix)
        except FileNotFoundError:
            return
        for name in names:
            if not SAFE.fullmatch(name):
                continue
            key = f"{prefix}/{name}"
            try:
                modified = storage.get_modified_time(key)
                run_id, token = UUID(name[:36]), UUID(name[37:73])
            except (FileNotFoundError, ValueError):
                continue
            if timezone.is_naive(modified):
                modified = timezone.make_aware(modified)
            if modified > cutoff or ReportRun.objects.filter(storage_key=key).exists() or ReportRun.objects.filter(pk=run_id, claim_id=token, status="running").exists():
                continue
            self.stdout.write(f"Orphan: {key}")
            if options["delete"]:
                storage.delete(key)
