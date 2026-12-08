from datetime import date, datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.core.exceptions import ValidationError


VALID_WORKING_DAYS = frozenset(range(7))
MAX_WORKING_DAYS = 7
MAX_TIMEZONE_LENGTH = 64


def validate_timezone(value):
    if not isinstance(value, str) or not value or len(value) > MAX_TIMEZONE_LENGTH:
        raise ValidationError("Invalid timezone.", code="invalid_timezone")

    try:
        ZoneInfo(value)
    except (ZoneInfoNotFoundError, ValueError, TypeError) as exc:
        raise ValidationError("Invalid timezone.", code="invalid_timezone") from exc


def validate_working_days(value):
    if not isinstance(value, list) or not value or len(value) > MAX_WORKING_DAYS:
        raise ValidationError("Working days must be unique integers between 0 and 6.", code="invalid_working_days")

    seen = set()

    for day in value:
        if type(day) is not int or day not in VALID_WORKING_DAYS or day in seen:
            raise ValidationError("Working days must be unique integers between 0 and 6.", code="invalid_working_days")

        seen.add(day)


def validate_time_off_dates(*, start_date, end_date):
    errors = {}

    if not isinstance(start_date, date) or isinstance(start_date, datetime):
        errors["start_date"] = "A valid start date is required."

    if not isinstance(end_date, date) or isinstance(end_date, datetime):
        errors["end_date"] = "A valid end date is required."

    if errors:
        raise ValidationError(errors)

    if start_date > end_date:
        raise ValidationError({"end_date": "End date must be on or after start date."})