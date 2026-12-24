"""Transaction-local actor attribution. Never trust actor IDs from HTTP payloads."""
from contextlib import contextmanager
from uuid import UUID, uuid4

from django.db import connections, transaction
from .constants import AUDIT_DB_ALIAS
from .enums import AuditSource


_KEYS = ("cf076.actor_id", "cf076.request_id", "cf076.source")


def _uuid(value):
    return "" if value is None else str(UUID(str(value)))


@contextmanager
def audit_context(*, actor_id=None, request_id=None, source=AuditSource.SYSTEM, using=AUDIT_DB_ALIAS):
    """Bind the executing principal within an existing transaction; nest safely."""
    if source not in AuditSource.values:
        raise ValueError("Invalid audit source.")
    connection = connections[using]
    if connection.vendor != "postgresql" or not connection.in_atomic_block:
        raise RuntimeError("Audit context requires an active PostgreSQL transaction.")
    values = (_uuid(actor_id), _uuid(request_id or uuid4()), str(source))
    with connection.cursor() as cursor:
        cursor.execute("SELECT current_setting(%s, true), current_setting(%s, true), current_setting(%s, true)", _KEYS)
        previous = cursor.fetchone()
        cursor.execute("SELECT set_config(%s,%s,true), set_config(%s,%s,true), set_config(%s,%s,true)", tuple(item for pair in zip(_KEYS, values) for item in pair))
    try:
        # A savepoint rolls back failed body statements before restoring GUCs.
        with transaction.atomic(using=using):
            yield UUID(values[1])
    finally:
        if not connection.needs_rollback:
            with connection.cursor() as cursor:
                cursor.execute("SELECT set_config(%s,%s,true), set_config(%s,%s,true), set_config(%s,%s,true)", tuple(item for pair in zip(_KEYS, (value or "" for value in previous)) for item in pair))
