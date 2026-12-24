from datetime import datetime, time, timedelta, timezone as utc_timezone
from zoneinfo import ZoneInfo
from collections import defaultdict

from django.db import transaction
from django.db.models import Q
from django.utils import timezone
import structlog

from campaignflow.campaigns.models import Campaign
from campaignflow.content.models import ContentItem
from campaignflow.tasks.models import Task
from campaignflow.organization.models import WorkspaceMember
from .constants import MAX_REMINDER_HOURS, REMINDER_BATCH_SIZE, REMINDER_LOOKBACK_DAYS, EVENT_CATEGORY
from .enums import EventType as E, ResourceType as R, Audience, EmailMode
from .models import NotificationEvent, NotificationReminderSettings, ReminderCursor
from .permissions import NotificationPermission as P
from .selectors import TASK_OPEN, CONTENT_OPEN, NotificationSelector as S
from .services import preference
from .utils import key

logger = structlog.get_logger(__name__)

KINDS = (R.TASK, R.CONTENT, R.CAMPAIGN)


def active_campaign_filter(prefix=""):
    return Q(**{prefix + "is_archived": False}) & (Q(**{prefix + "client_id__isnull": True}) | Q(**{prefix + "client__is_archived": False}))


def deadline_events(kind, row):
    if kind == R.TASK:
        return [("due", row.due_at, E.TASK_DUE, E.TASK_OVERDUE)]
    if kind == R.CONTENT:
        return [("publication", row.publication_at, E.CONTENT_DUE, E.CONTENT_OVERDUE)]
    tz = ZoneInfo(row.workspace.timezone)
    return [
        ("start", datetime.combine(row.starts_on, time.min, tzinfo=tz) if row.starts_on else None, E.CAMPAIGN_MILESTONE, None),
        ("end", datetime.combine(row.ends_on + timedelta(days=1), time.min, tzinfo=tz) if row.ends_on and row.ends_on.year < 9999 else None, E.CAMPAIGN_MILESTONE, E.CAMPAIGN_OVERDUE),
        ("launch", row.launch_at, E.CAMPAIGN_MILESTONE, None),
    ]


def reminder_slots(deadline, now, setting, allow_overdue):
    if not setting.enabled or deadline is None:
        return []
    remaining = deadline - now
    if remaining <= timedelta(0):
        return ["overdue"] if allow_overdue and setting.overdue and remaining >= -timedelta(days=REMINDER_LOOKBACK_DAYS) else []
    # If multiple thresholds already passed, emit only the nearest one.
    slots = [h for h in (setting.first_hours, setting.second_hours) if h and remaining <= timedelta(hours=h)]
    return [min(slots)] if slots else []


def reminder_still_eligible(event, member, now):
    """Revalidate queued reminders against current policy and exact deadline."""
    from django.utils.dateparse import parse_datetime
    deadline = parse_datetime(event.payload.get("deadline", ""))
    if deadline is None or timezone.is_naive(deadline):
        return False
    if event.resource_type == R.CAMPAIGN:
        source = S.campaigns(event.workspace_id).filter(pk=event.resource_id).select_related("workspace").only("id", "workspace_id", "workspace__id", "workspace__timezone", "starts_on", "ends_on", "launch_at").first()
        if source is None or not any(name == event.payload.get("milestone") and actual == deadline for name, actual, _, _ in deadline_events(R.CAMPAIGN, source)):
            return False
    setting = S.reminder_settings([member.pk]).first() or NotificationReminderSettings(member_id=member.pk)
    return event.payload.get("reminder_slot") in reminder_slots(deadline, now, setting, event.event_type in (E.TASK_OVERDUE, E.CONTENT_OVERDUE, E.CAMPAIGN_OVERDUE))


class NotificationReminderService:
    @staticmethod
    def queryset(kind, now):
        low, high = now - timedelta(days=REMINDER_LOOKBACK_DAYS), now + timedelta(hours=MAX_REMINDER_HOURS)
        if kind == R.TASK:
            return Task.objects.filter(TASK_OPEN, active_campaign_filter("campaign__"), due_at__gte=low, due_at__lte=high, assignee_id__isnull=False).only("id", "campaign_id", "campaign__workspace_id", "assignee_id", "due_at").select_related("campaign")
        if kind == R.CONTENT:
            return ContentItem.objects.filter(CONTENT_OPEN, active_campaign_filter("campaign__"), is_archived=False, publication_at__gte=low, publication_at__lte=high, assignee_id__isnull=False).only("id", "campaign_id", "campaign__workspace_id", "assignee_id", "publication_at").select_related("campaign")
        # Date fields use workspace-local dates; pad UTC search bounds by a day.
        first_date, last_date = low.date() - timedelta(days=1), high.date() + timedelta(days=1)
        return Campaign.objects.filter(active_campaign_filter()).exclude(status__in=("completed", "cancelled")).filter(Q(starts_on__range=(first_date, last_date)) | Q(ends_on__range=(first_date, last_date)) | Q(launch_at__range=(low, high))).select_related("workspace").only("id", "workspace_id", "workspace__id", "workspace__timezone", "starts_on", "ends_on", "launch_at")

    @classmethod
    @transaction.atomic
    def scan_batch(cls, kind):
        if kind not in KINDS:
            raise ValueError("Unsupported reminder resource.")
        cursor, _ = ReminderCursor.objects.get_or_create(kind=kind)
        cursor = ReminderCursor.objects.select_for_update(of=("self",)).get(pk=cursor.pk)
        now = timezone.now()
        queryset = cls.queryset(kind, now)
        if cursor.last_id:
            queryset = queryset.filter(pk__gt=cursor.last_id)
        rows = list(queryset.order_by("pk")[:REMINDER_BATCH_SIZE])
        if not rows:
            cursor.last_id = None
            cursor.save(update_fields=["last_id", "updated_at"])
            return 0
        workspace_ids = {row.workspace_id if kind == R.CAMPAIGN else row.campaign.workspace_id for row in rows}
        if kind == R.CAMPAIGN:
            members = list(WorkspaceMember.objects.filter(workspace_id__in=workspace_ids, role__in=P.MANAGEMENT, user__is_active=True).values("id", "workspace_id"))
        else:
            members = list(WorkspaceMember.objects.filter(pk__in=[row.assignee_id for row in rows], workspace_id__in=workspace_ids, role__in=P.INTERNAL, user__is_active=True).values("id", "workspace_id"))
        by_workspace = defaultdict(list)
        members_by_id = {row["id"]: row for row in members}
        for member in members:
            by_workspace[member["workspace_id"]].append(member["id"])
        member_ids = list(members_by_id)
        reminders = {row.member_id: row for row in S.reminder_settings(member_ids)}
        category = EVENT_CATEGORY[{R.TASK: E.TASK_DUE, R.CONTENT: E.CONTENT_DUE, R.CAMPAIGN: E.CAMPAIGN_MILESTONE}[kind]]
        prefs = {(row.member_id, row.category): row for row in S.preferences(member_ids).filter(category=category)}
        events = []
        for row in rows:
            ws = row.workspace_id if kind == R.CAMPAIGN else row.campaign.workspace_id
            recipients = by_workspace[ws] if kind == R.CAMPAIGN else ([row.assignee_id] if row.assignee_id in members_by_id and members_by_id[row.assignee_id]["workspace_id"] == ws else [])
            for member_id in recipients:
                in_app, mode = preference(prefs, member_id, category)
                if not in_app and mode == EmailMode.OFF:
                    continue
                settings = reminders.get(member_id) or NotificationReminderSettings(member_id=member_id)
                for milestone, deadline, upcoming, overdue in deadline_events(kind, row):
                    for slot in reminder_slots(deadline, now, settings, overdue is not None):
                        deadline_iso = deadline.astimezone(utc_timezone.utc).isoformat()
                        event_type = overdue if slot == "overdue" else upcoming
                        dedupe = key("reminder", ws, kind, row.pk, member_id, milestone, deadline_iso, slot)
                        events.append(NotificationEvent(workspace_id=ws, event_type=event_type, resource_type=kind, resource_id=row.pk, audience=Audience.INTERNAL, recipient_hint=member_id, dedupe_key=dedupe, payload={"deadline": deadline_iso, "milestone": milestone, "reminder_slot": slot}))
        # PostgreSQL ON CONFLICT prevents duplicate reminder events even when
        # overlapping scans or retries reach the same deadline.
        NotificationEvent.objects.bulk_create(events, ignore_conflicts=True, batch_size=200)
        cursor.last_id = rows[-1].pk if len(rows) == REMINDER_BATCH_SIZE else None
        cursor.save(update_fields=["last_id", "updated_at"])
        logger.info("notification_reminders_scanned", kind=str(kind), resources=len(rows), candidates=len(events))
        return len(rows)
