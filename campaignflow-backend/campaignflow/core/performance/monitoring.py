import logging
from functools import wraps
from time import perf_counter

from django.conf import settings
from django.db import connection

logger = logging.getLogger("campaignflow.performance")


def monitor_operation(operation_name):
    def decorator(function):
        @wraps(function)
        def wrapper(*args, **kwargs):
            started_at = perf_counter()
            query_count = 0
            status = "success"

            def count_queries(execute, sql, params, many, context):
                nonlocal query_count
                query_count += 1
                return execute(sql, params, many, context)

            try:
                with connection.execute_wrapper(count_queries):
                    return function(*args, **kwargs)
            except Exception:
                status = "failed"
                raise
            finally:
                duration_ms = round((perf_counter() - started_at) * 1000, 2)
                slow_threshold = getattr(settings, "CF_SLOW_REQUEST_MS", 500)
                query_threshold = getattr(settings, "CF_QUERY_WARNING_COUNT", 50)

                log = logger.warning if duration_ms >= slow_threshold or query_count >= query_threshold else logger.info

                log("operation_finished", extra={"operation": operation_name, "duration_ms": duration_ms, "query_count": query_count, "operation_status": status})

        return wrapper

    return decorator