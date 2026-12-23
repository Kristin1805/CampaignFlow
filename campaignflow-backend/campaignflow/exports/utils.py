import hashlib
import json
import math
import re
from datetime import date, datetime
from decimal import Decimal
from zoneinfo import ZoneInfo
from uuid import UUID

from .exceptions import ExportLimitExceeded

FORMULA_PREFIXES = ("=", "+", "-", "@")
ILLEGAL_XML = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]")


def json_safe(value):
    def default(obj):
        if isinstance(obj, (date, datetime)):
            return obj.isoformat()
        if isinstance(obj, (Decimal, UUID)):
            return str(obj)
        raise TypeError(type(obj).__name__)
    return json.loads(json.dumps(value, default=default, allow_nan=False))


def fingerprint(value):
    return hashlib.sha256(json.dumps(json_safe(value), sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8")).hexdigest()


def sanitize_export_string(value):
    # Escape spreadsheet formula indicators even after leading whitespace.
    if value.lstrip().startswith(FORMULA_PREFIXES) or value.startswith(("\t", "\r", "\n")):
        return "'" + value
    return value


def normalize_export_value(value, *, timezone_name="UTC", xlsx=False):
    if value is None:
        return ""
    if isinstance(value, datetime):
        if value.utcoffset() is not None:
            value = value.astimezone(ZoneInfo(timezone_name))
        # Keep the UTC offset explicit (including during DST folds).
        return value.isoformat(sep=" ")
    if isinstance(value, date):
        return value
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float, Decimal)):
        if isinstance(value, Decimal) and not value.is_finite() or isinstance(value, float) and not math.isfinite(value):
            raise ExportLimitExceeded("Non-finite numeric values cannot be exported.")
        # Excel stores only 15 significant decimal digits; preserve higher precision as text.
        if xlsx and (isinstance(value, int) and len(str(abs(value))) > 15 or isinstance(value, Decimal) and (len(value.as_tuple().digits) > 15 or abs(value.adjusted()) > 300)):
            return str(value)
        return value
    if isinstance(value, (dict, list, tuple)):
        value = json.dumps(value, ensure_ascii=False, default=str, allow_nan=False)
    value = str(value)
    if xlsx:
        if ILLEGAL_XML.search(value):
            raise ExportLimitExceeded("An Excel cell contains unsupported control characters. Use CSV or correct the source.")
        if len(value.encode("utf-16-le")) // 2 > 32767:
            raise ExportLimitExceeded("An Excel cell exceeds 32767 characters. Use CSV or omit that column.")
        # Actual XLSX cell type is explicitly string; no visible leading apostrophe needed.
        return value
    if "\x00" in value:
        raise ExportLimitExceeded("A CSV cell contains a NUL character.")
    return sanitize_export_string(value)
