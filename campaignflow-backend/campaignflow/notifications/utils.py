from datetime import datetime, time, timedelta, timezone
from hashlib import sha256
from zoneinfo import ZoneInfo
import json


def key(*parts):
    return sha256(json.dumps([str(part) for part in parts], separators=(",", ":"), ensure_ascii=True).encode()).hexdigest()


def next_digest_time(now, timezone_name, mode):
    """Fixed 09:00 workspace-local time, strictly after now."""
    tz = ZoneInfo(timezone_name)
    local = now.astimezone(tz)
    day = local.date()
    if mode == "weekly":
        day += timedelta(days=(7 - day.weekday()) % 7)
    candidate = datetime.combine(day, time(9), tzinfo=tz)
    if candidate <= local:
        day += timedelta(days=7 if mode == "weekly" else 1)
        candidate = datetime.combine(day, time(9), tzinfo=tz)
    return candidate.astimezone(timezone.utc)


def retry_delay(attempt):
    return timedelta(seconds=min(3600, 30 * 2 ** min(attempt - 1, 7)))


def notification_label(event_type):
    from .enums import EventType
    return EventType(event_type).label
