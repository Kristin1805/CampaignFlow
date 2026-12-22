import re
from datetime import timedelta
from uuid import UUID

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from campaignflow.media.selectors import MediaSelector
from campaignflow.media.storage import private_storage
from campaignflow.imports.models import ImportJob


class Command(BaseCommand):
    help = "Report unused import files older than seven days; delete only with --apply."

    def add_arguments(self, parser):
        parser.add_argument("workspace_id", type=UUID)
        parser.add_argument("--apply", action="store_true")

    def handle(self, *args, **options):
        workspace_id = options["workspace_id"]
        storage = private_storage()
        prefix = f"{workspace_id}/imports"
        cutoff = timezone.now() - timedelta(days=7)
        with transaction.atomic():
            MediaSelector.lock_workspace(workspace_id)
            try:
                _, names = storage.listdir(prefix)
            except FileNotFoundError:
                return
            except NotImplementedError as exc:
                raise CommandError("Storage does not support listing.") from exc
            for name in sorted(names):
                # Never traverse or touch non-import paths.
                if not re.fullmatch(r"[a-f0-9]{32}(?:_[A-Za-z0-9]+)?\.(?:csv|xlsx)", name):
                    continue
                key = f"{prefix}/{name}"
                if ImportJob.objects.filter(source_key=key).exists():
                    continue
                try:
                    modified = storage.get_modified_time(key)
                except FileNotFoundError:
                    continue
                if timezone.is_naive(modified):
                    modified = timezone.make_aware(modified, timezone.get_default_timezone())
                if modified >= cutoff:
                    continue
                if options["apply"]:
                    storage.delete(key)
                self.stdout.write(f"{'Deleted' if options['apply'] else 'Orphan'}: {key}")
