import hashlib
import json
from datetime import datetime, date, time, timezone
from decimal import Decimal, InvalidOperation
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.core.serializers.json import DjangoJSONEncoder
from rest_framework.exceptions import ValidationError

from .constants import CONTENT_FIELDS, TASK_FIELDS, CONTENT_ALIASES, TASK_ALIASES, DATE_FORMATS
from .enums import ImportTarget, MatchMode
from .parsers import header_key


class ImportJSONEncoder(DjangoJSONEncoder):
    def default(self, value):
        if isinstance(value, (datetime, date, time)):
            return value.isoformat()
        return super().default(value)


def json_value(value):
    return json.loads(json.dumps(value, cls=ImportJSONEncoder, allow_nan=False))


def fingerprint(value):
    return hashlib.sha256(json.dumps(json_value(value), sort_keys=True, ensure_ascii=False,
                                     separators=(",", ":"), allow_nan=False).encode("utf-8")).hexdigest()


def allowed_fields(target, table=None):
    if target == ImportTarget.CONTENT:
        return CONTENT_FIELDS
    if target == ImportTarget.TASKS:
        return TASK_FIELDS
    return {"record_id"} | {c["id"] for c in table.columns if c.get("editable", True) and c["type"] != "calculated"}


def suggested_mapping(target, headers, table=None):
    allowed = allowed_fields(target, table)
    aliases = {}
    if target == ImportTarget.CONTENT:
        aliases = dict(CONTENT_ALIASES)
    elif target == ImportTarget.TASKS:
        aliases = dict(TASK_ALIASES)
    else:
        aliases = {"id": "record_id", "row id": "record_id", "record id": "record_id"}
        for column in table.columns:
            if column["id"] in allowed:
                label = header_key(column.get("label") or column.get("name") or column["id"])
                # Ambiguous labels are not auto-selected.
                if label in aliases and aliases[label] != column["id"]:
                    aliases[label] = None
                else:
                    aliases[label] = column["id"]
    canonical = {header_key(field): field for field in allowed}
    suggested, used = {}, set()
    for header in headers:
        key = header_key(header)
        field = canonical.get(key, aliases.get(key))
        if field in allowed and field not in used:
            suggested[header] = field
            used.add(field)
    return suggested


def validate_mapping(target, headers, config, table=None):
    mapping = config.get("mapping")
    if mapping is None:
        mapping = suggested_mapping(target, headers, table)
    if not isinstance(mapping, dict) or not mapping:
        raise ValidationError({"mapping": "Map at least one source column."})
    fields = allowed_fields(target, table)
    if set(mapping) - set(headers) or set(mapping.values()) - fields:
        raise ValidationError({"mapping": "Unknown source header or unsupported destination field."})
    if len(set(mapping.values())) != len(mapping):
        raise ValidationError({"mapping": "Map each destination field only once."})
    mode = config["match_mode"]
    if mode == MatchMode.TITLE:
        if target == ImportTarget.DOCUMENT_ROWS or "title" not in mapping.values():
            raise ValidationError({"match_mode": "Title matching requires a title column on content/tasks."})
        if "record_id" in mapping.values():
            raise ValidationError({"mapping": "Choose either title or record_id matching."})
    if mode == MatchMode.TABLE_COLUMN:
        column = config.get("match_column")
        if target != ImportTarget.DOCUMENT_ROWS or not column or column == "record_id" or column not in mapping.values():
            raise ValidationError({"match_column": "Map an editable document column to match by."})
        if "record_id" in mapping.values():
            raise ValidationError({"mapping": "Choose either table_column or record_id matching."})
    return mapping


def mapped_values(raw, mapping):
    # Blank cells mean unspecified, not destructive overwrite. Explicit []
    # is supported for list fields; use normal APIs to clear other fields.
    return {field: raw[header] for header, field in mapping.items()
            if raw.get(header) is not None and str(raw[header]).strip() != ""}


def parse_list(value):
    if isinstance(value, list):
        items = value
    elif isinstance(value, str) and value.strip().startswith("["):
        try:
            items = json.loads(value)
        except ValueError as exc:
            raise ValidationError("Invalid JSON list.") from exc
    else:
        items = str(value).split(",")
    if not isinstance(items, list) or any(not isinstance(item, str) or not item.strip() for item in items):
        raise ValidationError("Expected a list of non-empty values.")
    return [item.strip() for item in items]


def parse_date(value, date_format):
    text = str(value).strip()
    try:
        return date.fromisoformat(text)
    except ValueError:
        fmt = DATE_FORMATS[date_format]
        if fmt:
            try:
                return datetime.strptime(text, fmt).date()
            except ValueError:
                pass
    raise ValidationError("Invalid date for the selected format.")


def parse_datetime(value, date_format, timezone_name, default_time="09:00"):
    text = str(value).strip()
    result = None
    if "T" in text or " " in text:
        try:
            result = datetime.fromisoformat(text)
        except ValueError:
            fmt = DATE_FORMATS[date_format]
            if fmt:
                for suffix in (" %H:%M", " %H:%M:%S"):
                    try:
                        result = datetime.strptime(text, fmt + suffix)
                        break
                    except ValueError:
                        continue
    if result is None:
        result = datetime.combine(parse_date(text, date_format), time.fromisoformat(default_time))
    if result.tzinfo is not None:
        return result
    try:
        zone = ZoneInfo(timezone_name)
    except ZoneInfoNotFoundError as exc:
        raise ValidationError("Unknown workspace timezone.") from exc
    candidates = []
    for fold in (0, 1):
        possible = result.replace(tzinfo=zone, fold=fold)
        if possible.astimezone(timezone.utc).astimezone(zone).replace(tzinfo=None) == result:
            candidates.append(possible)
    if not candidates or len({candidate.utcoffset() for candidate in candidates}) != 1:
        raise ValidationError("Ambiguous or nonexistent local datetime; provide an explicit UTC offset.")
    return candidates[0]


def document_value(column, value, config, timezone_name):
    from campaignflow.documents.constants import TABLE_NUMERIC_FIELD_TYPES
    from campaignflow.documents.enums import DocumentFieldType as T

    kind = column["type"]
    if kind == T.DATE:
        return parse_date(value, config["date_format"]).isoformat()
    if kind == T.DATETIME:
        return parse_datetime(value, config["date_format"], timezone_name, config["default_time"]).isoformat()
    if kind == T.BOOLEAN:
        token = str(value).strip().casefold()
        if token in {"true", "yes", "1", "да"}:
            return True
        if token in {"false", "no", "0", "не"}:
            return False
        raise ValidationError("Expected a boolean.")
    if kind in TABLE_NUMERIC_FIELD_TYPES:
        try:
            number = Decimal(str(value).strip())
            if not number.is_finite() or abs(number.adjusted()) > 100:
                raise InvalidOperation
            if kind == T.INTEGER:
                if number != number.to_integral_value():
                    raise InvalidOperation
                return int(number)
            # Documents store JSON-safe decimal values, not binary floats.
            text = format(number, "f")
            return (text.rstrip("0").rstrip(".") if "." in text else text) if number else "0"
        except (InvalidOperation, ValueError) as exc:
            raise ValidationError("Invalid number.") from exc
    if kind == T.MULTI_SELECT:
        return parse_list(value)
    if kind == T.REFERENCE:
        try:
            return str(UUID(str(value).strip()))
        except ValueError as exc:
            raise ValidationError("Document reference must be an existing UUID.") from exc
    if kind == T.RICH_TEXT:
        raise ValidationError("Rich text import is not supported; use a plain text column.")
    return str(value)
