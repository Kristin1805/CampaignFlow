from functools import wraps
from .cache import get_cached_data
from .constants import CacheTimeout


def cached_operation(namespace, *, timeout=CacheTimeout.SHORT):
    """Opt-in; only for operations with live authorization before the call."""
    def decorator(function):
        @wraps(function)
        def wrapper(*args, workspace_id, user_id, permission_scope, cache_params=None, **kwargs):
            def load():
                return function(*args, workspace_id=workspace_id, user_id=user_id, permission_scope=permission_scope, **kwargs)
            # Arbitrary arguments may affect permissions or output. Require an
            # explicit canonical key; refuse automatic caching of extra arguments.
            if cache_params is None or args or kwargs:
                return load()
            return get_cached_data(workspace_id, namespace, user_id=user_id, permission_scope=permission_scope, params={"operation": f"{function.__module__}.{function.__qualname__}", "filters": cache_params}, loader=load, timeout=timeout)
        return wrapper
    return decorator
