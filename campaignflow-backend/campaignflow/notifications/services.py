from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import NotFound, ValidationError
import structlog

from .constants import DEFAULT_EMAIL_MODE, EVENT_CATEGORY, MAX_EVENT_ATTEMPTS
from .enums import EmailMode, EventStatus, DeliveryStatus, NotificationCategory
from .models import Notification, NotificationEvent, NotificationPreference, NotificationReminderSettings, EmailDelivery
from .permissions import NotificationPermission
from .selectors import NotificationSelector as S
from .recipients import RecipientSelector
from .utils import key, next_digest_time, retry_delay

logger = structlog.get_logger(__name__)


def preference(preferences, member_id, category):
    row = preferences.get((member_id, category))
    if row is None:
        return True, DEFAULT_EMAIL_MODE.get(category, EmailMode.OFF)
    return row.in_app, row.email_mode


class NotificationPreferenceService:
    @staticmethod
    def get(membership):
        prefs = {(r.member_id, r.category): r for r in S.preferences([membership.pk])}
        reminders = S.reminder_settings([membership.pk]).first()
        if reminders is None:
            reminders = NotificationReminderSettings(member=membership)
        categories = []
        for category in NotificationCategory.values:
            in_app, mode = preference(prefs, membership.pk, category)
            categories.append({"category": category, "in_app": in_app, "email_mode": mode})
        return {"categories": categories, "reminders": {"enabled": reminders.enabled, "first_hours": reminders.first_hours, "second_hours": reminders.second_hours, "overdue": reminders.overdue}}

    @classmethod
    @transaction.atomic
    def update(cls, *, membership, data):
        membership = NotificationPermission.refresh(membership=membership, lock=True)
        for row in sorted(data.get("categories", []), key=lambda item: item["category"]):
            NotificationPreference.objects.update_or_create(member=membership, category=row["category"], defaults={"in_app": row["in_app"], "email_mode": row["email_mode"]})
        if "reminders" in data:
            NotificationReminderSettings.objects.update_or_create(member=membership, defaults=data["reminders"])
        return cls.get(membership)


class NotificationService:
    @classmethod
    @transaction.atomic
    def mark_read(cls, *, membership, notification_id, read=True):
        membership = NotificationPermission.refresh(membership=membership, lock=True)
        from django.db.models import Q
        queryset = S.visible(membership, inbox=False).filter(pk=notification_id).filter(Q(in_app=True) | Q(email_delivery__isnull=False))
        notification = queryset.select_for_update(of=("self",)).first()
        if notification is None:
            raise NotFound("Notification not found.")
        if read and notification.read_at is None:
            notification.read_at = max(timezone.now(), notification.created_at)
        elif not read:
            notification.read_at = None
        else:
            return notification
        notification.save(update_fields=["read_at"])
        return notification

    @staticmethod
    @transaction.atomic
    def mark_all_read(*, membership):
        membership = NotificationPermission.refresh(membership=membership, lock=True)
        from django.db.models.functions import Greatest
        from django.db.models import Value, F
        return S.inbox(membership, unread=True).update(read_at=Greatest(Value(timezone.now()), F("created_at")))


class NotificationOutboxService:
    @staticmethod
    def deliveries_for(event, recipients, prefs, category, now):
        specs = {}
        for member in recipients:
            _, mode = preference(prefs, member.pk, category)
            if mode == EmailMode.OFF:
                continue
            due = now if mode == EmailMode.IMMEDIATE else next_digest_time(now, member.workspace.timezone, mode)
            dedupe = key("immediate", event.pk, member.pk) if mode == EmailMode.IMMEDIATE else key(mode, member.pk, due.isoformat())
            specs[dedupe] = (member, mode, due)
        if not specs:
            return {}
        EmailDelivery.objects.bulk_create([
            EmailDelivery(workspace_id=event.workspace_id, member_id=member.pk, mode=mode, dedupe_key=dedupe, due_at=due, available_at=due)
            for dedupe, (member, mode, due) in sorted(specs.items())
        ], ignore_conflicts=True, batch_size=200)
        deliveries = EmailDelivery.objects.filter(dedupe_key__in=specs).order_by("dedupe_key").select_for_update(of=("self",))
        result = {}
        for delivery in deliveries:
            member, mode, due = specs[delivery.dedupe_key]
            if delivery.workspace_id != event.workspace_id or delivery.member_id != member.pk or delivery.mode != mode:
                raise RuntimeError("Delivery scope mismatch.")
            if delivery.status == DeliveryStatus.PENDING and not delivery.attempts:
                result[member.pk] = delivery.pk
            elif mode != EmailMode.IMMEDIATE:
                # A digest period was already claimed. Roll back fanout and
                # retry, using the next eligible period after the cutoff.
                raise RuntimeError("Digest period already started.")
        return result

    @classmethod
    def process_event(cls, event):
        now = timezone.now()
        category = EVENT_CATEGORY[event.event_type]
        recipients = list(RecipientSelector.resolve(event).select_related("workspace").only("id", "user_id", "workspace_id", "role", "workspace__id", "workspace__timezone"))
        if not recipients:
            return 0
        # Existing recipient rows protect replay even if an operator resets
        # a processed event. A complete new event commits atomically.
        existing = set(Notification.objects.filter(event=event).values_list("recipient_id", flat=True))
        prefs = {(row.member_id, row.category): row for row in S.preferences([m.pk for m in recipients]).filter(category=category)}
        recipients = [member for member in recipients if member.pk not in existing]
        if event.dedupe_key and "reminder_slot" in event.payload:
            from .reminders import reminder_still_eligible
            recipients = [member for member in recipients if reminder_still_eligible(event, member, now)]
        deliveries = cls.deliveries_for(event, recipients, prefs, category, now)
        rows = []
        for member in recipients:
            in_app, mode = preference(prefs, member.pk, category)
            if not in_app and mode == EmailMode.OFF:
                continue
            delivery_id = deliveries.get(member.pk)
            if in_app or delivery_id:
                rows.append(Notification(event=event, recipient_id=member.pk, category=category, in_app=in_app, email_delivery_id=delivery_id, created_at=now))
        Notification.objects.bulk_create(rows, batch_size=200)
        return len(rows)

    @classmethod
    @transaction.atomic
    def process_next(cls):
        event = S.next_event()
        if event is None:
            return False
        now = timezone.now()
        event.attempts += 1
        try:
            with transaction.atomic():
                count = cls.process_event(event)
        except Exception as exc:
            event.error_code = type(exc).__name__[:80]
            if event.attempts >= MAX_EVENT_ATTEMPTS:
                event.status, event.processed_at = EventStatus.FAILED, now
            else:
                event.available_at = now + retry_delay(event.attempts)
            logger.warning("notification_event_failed", event_id=event.pk, workspace_id=str(event.workspace_id), attempts=event.attempts, error_code=event.error_code)
        else:
            event.status, event.processed_at, event.error_code = EventStatus.DONE, now, ""
            logger.info("notification_event_processed", event_id=event.pk, workspace_id=str(event.workspace_id), recipients=count)
        event.save(update_fields=["attempts", "status", "available_at", "processed_at", "error_code"])
        return True
