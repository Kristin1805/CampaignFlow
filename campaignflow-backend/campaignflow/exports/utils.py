import json
from datetime import date, datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

from django.utils import timezone


FORMULA_PREFIXES = ("=", "+", "-", "@")


def sanitize_export_string(value: str) -> str:
    normalized = value.lstrip()

    if (
        normalized.startswith(FORMULA_PREFIXES)
        or value.startswith(("\t", "\r", "\n"))
    ):
        return f"'{value}"

    return value


def normalize_export_value(value, *, timezone_name: str = "UTC",):
    if value is None:
        return ""

    if isinstance(value, datetime):
        if timezone.is_aware(value):
            value = value.astimezone(ZoneInfo(timezone_name))

        return value.replace(tzinfo=None)

    if isinstance(value, date):
        return value

    if isinstance(value, (bool, int, float, Decimal)):
        return value

    if isinstance(value, (dict, list, tuple)):
        value = json.dumps(
            value,
            ensure_ascii=False,
            default=str,
        )

    return sanitize_export_string(str(value))