from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db.models import Q
from django.utils import timezone

from campaignflow.media.constants import PREVIEW_LEASE_SECONDS, PREVIEW_MAX_ATTEMPTS
from campaignflow.media.enums import PreviewStatus
from campaignflow.media.models import MediaBlob
from campaignflow.media.preview_services import process_preview


class Command(BaseCommand):
    help = "Process queued/failed media previews and recover expired worker leases."

    def add_arguments(self, parser):
        parser.add_argument("--limit", type=int, default=100)

    def handle(self, *args, **options):
        limit = max(1, min(options["limit"], 1000))
        expired = timezone.now() - timedelta(seconds=PREVIEW_LEASE_SECONDS)
        ids = list(MediaBlob.objects.filter(
            Q(preview_status__in=[PreviewStatus.PENDING, PreviewStatus.FAILED], preview_attempts__lt=PREVIEW_MAX_ATTEMPTS)
            | Q(preview_status=PreviewStatus.PROCESSING, preview_started_at__lt=expired),
        ).order_by("created_at", "id").values_list("pk", flat=True)[:limit])
        completed = sum(bool(process_preview(pk)) for pk in ids)
        self.stdout.write(f"Processed {len(ids)} candidates; {completed} ready.")
