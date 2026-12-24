from datetime import timedelta

from celery import shared_task
from django.conf import settings
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
import structlog

from .constants import EVENT_BATCH_SIZE, EMAIL_BATCH_SIZE, RETENTION_BATCH_SIZE, DEFAULT_RETENTION_DAYS
from .email_services import EmailDeliveryService
from .enums import DeliveryStatus, EventStatus
from .models import Notification, NotificationEvent, EmailDelivery
from .reminders import NotificationReminderService, KINDS
from .services import NotificationOutboxService

logger = structlog.get_logger(__name__)


@shared_task(ignore_result=True, time_limit=120, soft_time_limit=110)
def process_notification_events():
    for _ in range(EVENT_BATCH_SIZE):
        if not NotificationOutboxService.process_next():
            break


@shared_task(ignore_result=True, time_limit=120, soft_time_limit=110)
def deliver_notification_emails():
    EmailDeliveryService.expire_claims()
    for _ in range(EMAIL_BATCH_SIZE):
        if not EmailDeliveryService.process_next():
            break


@shared_task(ignore_result=True, time_limit=120, soft_time_limit=110)
def scan_notification_reminders():
    for kind in KINDS:
        NotificationReminderService.scan_batch(kind)


def delete_batch(queryset):
    with transaction.atomic():
        ids = list(queryset.select_for_update(skip_locked=True, of=("self",)).values_list("pk", flat=True)[:RETENTION_BATCH_SIZE])
        if ids:
            queryset.model.objects.filter(pk__in=ids).delete()
        return len(ids)


@shared_task(ignore_result=True, time_limit=120, soft_time_limit=110)
def purge_notification_history():
    days = max(30, min(730, int(getattr(settings, "NOTIFICATIONS_RETENTION_DAYS", DEFAULT_RETENTION_DAYS))))
    cutoff = timezone.now() - timedelta(days=days)
    # Preserve work in progress, uncertain attempts until retention, and
    # reminder keys for longer than the scheduler's seven-day catch-up.
    notifications = Notification.objects.filter(created_at__lt=cutoff).filter(
        Q(email_delivery__isnull=True)
        | Q(email_delivery__status__in=(DeliveryStatus.SENT, DeliveryStatus.FAILED, DeliveryStatus.SUPPRESSED, DeliveryStatus.UNCERTAIN))
    ).order_by("created_at", "pk")
    n = delete_batch(notifications)
    e = delete_batch(NotificationEvent.objects.filter(status__in=(EventStatus.DONE, EventStatus.FAILED), processed_at__lt=cutoff, notifications__isnull=True).order_by("processed_at", "pk"))
    d = delete_batch(EmailDelivery.objects.filter(status__in=(DeliveryStatus.SENT, DeliveryStatus.FAILED, DeliveryStatus.SUPPRESSED, DeliveryStatus.UNCERTAIN), finished_at__lt=cutoff, notifications__isnull=True).order_by("finished_at", "pk"))
    logger.info("notification_retention_completed", notifications=n, events=e, deliveries=d)
