import hashlib
import json
from uuid import uuid4

import structlog
from django.conf import settings
from django.core.cache import caches
from django.db import transaction

from .constants import CACHE_TTL_SECONDS, CACHE_GENERATION_TTL_SECONDS, CACHE_VERSION

logger = structlog.get_logger(__name__)
MISS = object()


def configured_cache():
    return caches[getattr(settings, "DASHBOARD_CACHE_ALIAS", "default")]


def generation_key(workspace_id):
    return f"dashboard:{CACHE_VERSION}:generation:{workspace_id}"


def invalidate_workspace(workspace_id, *, using="default"):
    if not workspace_id:
        return

    def rotate():
        try:
            configured_cache().set(generation_key(workspace_id), uuid4().hex, timeout=CACHE_GENERATION_TTL_SECONDS)
        except Exception as exc:
            logger.warning("dashboard_cache_invalidation_failed", workspace_id=str(workspace_id), error_type=type(exc).__name__)

    transaction.on_commit(rotate, using=using)


def generation(cache, workspace_id):
    key = generation_key(workspace_id)
    value = cache.get(key)
    if value is not None:
        return value
    proposed = uuid4().hex
    cache.add(key, proposed, timeout=CACHE_GENERATION_TTL_SECONDS)
    return cache.get(key)


def cached_summary(scope, section, filters, compute):
    """Call only after live permission and scope validation; never cache personal queues."""
    if scope.personal or scope.membership.role not in ("admin", "manager") or getattr(settings, "DASHBOARD_CACHE_TTL", CACHE_TTL_SECONDS) <= 0 or transaction.get_connection().in_atomic_block:
        return compute()
    cache = None
    key = None
    try:
        cache = configured_cache()
        epoch = generation(cache, scope.workspace.pk)
        if epoch is not None:
            payload = {"workspace": scope.workspace.pk, "user": scope.membership.user_id, "membership": scope.membership.pk, "role": scope.membership.role, "generation": epoch, "section": section, "campaign": scope.campaign_id, "client": scope.client_id, "date_from": scope.date_from, "date_to": scope.date_to, "timezone": scope.workspace.timezone, "today": scope.today, "grouping": scope.grouping, "upcoming_days": scope.upcoming_days, "filters": filters}
            digest = hashlib.sha256(json.dumps(payload, sort_keys=True, default=str, separators=(",", ":")).encode()).hexdigest()
            key = f"dashboard:{CACHE_VERSION}:{digest}"
            value = cache.get(key, MISS)
            # Backends can deserialize a different sentinel instance; our
            # values are always dicts, so do not depend on object identity.
            if isinstance(value, dict) and generation(cache, scope.workspace.pk) == epoch:
                return value
    except Exception as exc:
        logger.warning("dashboard_cache_read_failed", workspace_id=str(scope.workspace.pk), error_type=type(exc).__name__)
        key = None
    result = compute()
    if key is not None:
        try:
            if generation(cache, scope.workspace.pk) == epoch:
                cache.set(key, result, timeout=min(CACHE_TTL_SECONDS, int(getattr(settings, "DASHBOARD_CACHE_TTL", CACHE_TTL_SECONDS))))
        except Exception as exc:
            logger.warning("dashboard_cache_write_failed", workspace_id=str(scope.workspace.pk), error_type=type(exc).__name__)
    return result
