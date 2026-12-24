from datetime import date, datetime, timedelta, timezone
from hashlib import sha256
from zoneinfo import ZoneInfo
from decimal import Decimal
from uuid import UUID
import json
import re


def json_safe(value):
    def default(obj):
        if isinstance(obj, (Decimal, UUID)):
            return str(obj)
        if isinstance(obj, (date, datetime)):
            return obj.isoformat()
        raise TypeError(type(obj).__name__)
    return json.loads(json.dumps(value, default=default, allow_nan=False, ensure_ascii=False))


def fingerprint(value):
    return sha256(json.dumps(json_safe(value), sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def color(value):
    if not isinstance(value, str) or not re.fullmatch(r"#[0-9A-Fa-f]{6}", value):
        raise ValueError("Color must be #RRGGBB.")
    return value.upper()


def next_slot(*, after, timezone_name, frequency, local_time, weekday=0, month_day=1):
    """First future local schedule slot; DST gaps shift forward, folds run once."""
    tz = ZoneInfo(timezone_name)
    local_day = after.astimezone(tz).date()
    for offset in range(63):
        day = local_day + timedelta(days=offset)
        if frequency == "weekly" and day.weekday() != weekday:
            continue
        if frequency == "monthly" and day.day != month_day:
            continue
        planned = datetime.combine(day, local_time.replace(tzinfo=None), tzinfo=tz, )
        candidate = planned.astimezone(timezone.utc)
        if candidate > after:
            return candidate
    raise ValueError("Unable to calculate next report schedule slot.")


def report_period(*, slot, timezone_name, frequency, period_mode, rolling_days=None):
    day = slot.astimezone(ZoneInfo(timezone_name)).date()
    if period_mode == "rolling_days":
        return day - timedelta(days=rolling_days), day - timedelta(days=1)
    if frequency == "daily":
        return day - timedelta(days=1), day - timedelta(days=1)
    if frequency == "weekly":
        monday = day - timedelta(days=day.weekday())
        return monday - timedelta(days=7), monday - timedelta(days=1)
    first = day.replace(day=1)
    end = first - timedelta(days=1)
    return end.replace(day=1), end


def retry_delay(attempt):
    return timedelta(seconds=min(900, 30 * 2 ** max(0, min(attempt - 1, 5))))
