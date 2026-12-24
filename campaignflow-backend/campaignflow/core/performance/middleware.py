import logging
from contextlib import ExitStack
from time import perf_counter
from django.conf import settings
from django.db import connections

logger = logging.getLogger("campaignflow.performance")

class QueryMetrics:
    def __init__(self):
        self.count = 0
        self.seconds = 0.0

    def __call__(self, execute, sql, params, many, context):
        start = perf_counter()
        try:
            return execute(sql, params, many, context)
        finally:
            self.count += 1
            self.seconds += perf_counter() - start

class PerformanceMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if not request.path.startswith(tuple(getattr(settings, "CAMPAIGNFLOW_API_PREFIXES", ("/api/",)))):
            return self.get_response(request)
        metrics, start, response = QueryMetrics(), perf_counter(), None
        try:
            with ExitStack() as stack:
                for alias in connections:
                    stack.enter_context(connections[alias].execute_wrapper(metrics))
                response = self.get_response(request)
                return response
        finally:
            elapsed = (perf_counter() - start) * 1000
            if elapsed >= getattr(settings, "CF_SLOW_REQUEST_MS", 500) or metrics.count >= getattr(settings, "CF_QUERY_WARNING_COUNT", 50):
                match = getattr(request, "resolver_match", None)
                logger.warning("slow_api_request", extra={"route": getattr(match, "route", None), "method": request.method, "status_code": getattr(response, "status_code", 500), "duration_ms": round(elapsed, 2), "query_count": metrics.count, "db_ms": round(metrics.seconds * 1000, 2)})
