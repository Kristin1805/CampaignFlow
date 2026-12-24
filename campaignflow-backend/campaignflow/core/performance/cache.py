import hashlib
import json
import logging
from uuid import uuid4

from django.core.cache import cache
from django.db import transaction

logger = logging.getLogger("campaignflow.performance")
DEFAULT_CACHE_TIMEOUT = 60
GENERATION_TIMEOUT = 86400
CACHE_PREFIX = "campaignflow:performance:v2"
MISS = object()


def generation_key(workspace_id, namespace):
    if not workspace_id or not namespace:
        raise ValueError("Workspace and namespace are required.")
    # Hash untrusted input so cache keys stay bounded and unambiguous.
    digest = hashlib.sha256(json.dumps([str(workspace_id), str(namespace)]).encode()).hexdigest()
    return f"{CACHE_PREFIX}:generation:{digest}"


def get_generation(workspace_id, namespace):
    key = generation_key(workspace_id, namespace)
    return cache.get_or_set(key, lambda: uuid4().hex, timeout=GENERATION_TIMEOUT)


def _key(workspace_id, namespace, user_id, permission_scope, params, generation):
    if not user_id or not permission_scope:
        raise ValueError("User and permission scope are required.")
    payload = {"workspace_id": str(workspace_id), "namespace": namespace, "user_id": str(user_id), "permission_scope": permission_scope, "generation": generation, "params": params or {}}
    digest = hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str).encode()).hexdigest()
    return f"{CACHE_PREFIX}:{digest}"


def build_cache_key(workspace_id, namespace, *, user_id, permission_scope, params=None):
    return _key(workspace_id, namespace, user_id, permission_scope, params, get_generation(workspace_id, namespace))


def get_cached_data(workspace_id, namespace, *, user_id, permission_scope, loader, params=None, timeout=DEFAULT_CACHE_TIMEOUT, using="default"):
    """Read-only materialized data, only AFTER live scope and permissions checks."""
    if not workspace_id or not namespace or not user_id or not permission_scope:
        raise ValueError("Workspace, namespace, user and permission scope are required.")
    if timeout <= 0 or transaction.get_connection(using).in_atomic_block:
        return loader()
    key = None
    try:
        version = get_generation(workspace_id, namespace)
        if version:
            key = _key(workspace_id, namespace, user_id, permission_scope, params, version)
            # Wrapper distinguishes cached None and misses on serialized backends.
            cached = cache.get(key)
            if isinstance(cached, dict) and "data" in cached and get_generation(workspace_id, namespace) == version:
                return cached["data"]
    except Exception:
        logger.warning("performance_cache_read_failed", exc_info=False)
        key = None
    result = loader()
    if key is not None:
        try:
            if get_generation(workspace_id, namespace) == version:
                cache.set(key, {"data": result}, timeout=min(timeout, DEFAULT_CACHE_TIMEOUT))
        except Exception:
            logger.warning("performance_cache_write_failed", exc_info=False)
    return result


def invalidate_workspace_cache(workspace_id, namespace):
    # The dashboard uses its own alias, cache keys and live scope validation.
    if namespace == "dashboard":
        from campaignflow.dashboard.cache import invalidate_workspace
        invalidate_workspace(workspace_id)
    try:
        cache.set(generation_key(workspace_id, namespace), uuid4().hex, timeout=GENERATION_TIMEOUT)
    except Exception:
        logger.warning("performance_cache_invalidation_failed", exc_info=False)


def invalidate_on_commit(workspace_id, *namespaces, using=None):
    if not workspace_id:
        raise ValueError("Workspace is required.")
    for namespace in set(namespaces):
        transaction.on_commit(lambda ns=namespace: invalidate_workspace_cache(workspace_id, ns), using=using, robust=True)
