import hashlib
import json
from datetime import datetime
from uuid import UUID

from django.core import signing
from django.utils.timezone import is_aware
from rest_framework.exceptions import ValidationError
from .constants import AUDIT_CURSOR_SALT, AUDIT_CURSOR_MAX_AGE
from .selectors import AuditSelector


def scope_hash(*, membership, filters):
    payload = {"workspace": str(membership.workspace_id), "member": str(membership.pk), "timezone": membership.workspace.timezone, "filters": {k:str(v) for k,v in filters.items()}}
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def encode_cursor(event, digest):
    return signing.dumps({"scope": digest, "at": event.occurred_at.isoformat(), "id": str(event.pk)}, salt=AUDIT_CURSOR_SALT, compress=True)


def decode_cursor(cursor, digest):
    try:
        data = signing.loads(cursor, salt=AUDIT_CURSOR_SALT, max_age=AUDIT_CURSOR_MAX_AGE)
        if data.get("scope") != digest:
            raise ValueError("Cursor scope mismatch")
        occurred_at = datetime.fromisoformat(data["at"])
        if not is_aware(occurred_at):
            raise ValueError("Naive cursor")
        return occurred_at, UUID(data["id"])
    except (signing.BadSignature, ValueError, TypeError, KeyError, AttributeError) as exc:
        raise ValidationError({"cursor": "Invalid, expired or mismatched cursor."}) from exc


def paginate(*, queryset, membership, filters, page_size, cursor=None):
    digest = scope_hash(membership=membership, filters=filters)
    if cursor:
        occurred_at, event_id = decode_cursor(cursor, digest)
        queryset = AuditSelector.after_cursor(queryset, occurred_at=occurred_at, event_id=event_id)
    rows = list(queryset[:page_size + 1])
    more = len(rows) > page_size
    rows = rows[:page_size]
    return rows, encode_cursor(rows[-1], digest) if more else None
