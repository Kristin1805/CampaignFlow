def integrate(namespace):
    middleware = list(namespace["MIDDLEWARE"])
    path = "campaignflow.core.performance.middleware.PerformanceMiddleware"
    if path not in middleware:
        middleware.insert(0, path)
    namespace["MIDDLEWARE"] = middleware
    namespace.setdefault("CF_SLOW_REQUEST_MS", 500)
    namespace.setdefault("CF_QUERY_WARNING_COUNT", 50)
    namespace.setdefault("CELERY_WORKER_PREFETCH_MULTIPLIER", 1)
    namespace.setdefault("CELERY_WORKER_MAX_TASKS_PER_CHILD", 100)
    namespace.setdefault("CELERY_WORKER_MAX_MEMORY_PER_CHILD", 512000)
