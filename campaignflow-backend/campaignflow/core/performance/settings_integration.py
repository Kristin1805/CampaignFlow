def integrate(namespace):
    middleware = list(namespace["MIDDLEWARE"])
    path = "campaignflow.core.performance.middleware.PerformanceMiddleware"

    if path not in middleware:
        middleware.insert(0, path)

    namespace["MIDDLEWARE"] = middleware
    namespace.setdefault("CF_SLOW_REQUEST_MS", 500)
    namespace.setdefault("CF_QUERY_WARNING_COUNT", 50)

    integrate_celery(namespace)


def integrate_celery(settings):
    defaults = {
        "CELERY_TASK_SOFT_TIME_LIMIT": 540,
        "CELERY_TASK_TIME_LIMIT": 600,
        "CELERY_WORKER_PREFETCH_MULTIPLIER": 1,
        "CELERY_WORKER_MAX_TASKS_PER_CHILD": 100,
        "CELERY_WORKER_MAX_MEMORY_PER_CHILD": 512000,
        "CELERY_BROKER_CONNECTION_RETRY_ON_STARTUP": True,
        "CELERY_TASK_TRACK_STARTED": True,
        "CELERY_RESULT_EXPIRES": 3600,
        "EMAIL_TIMEOUT": 30,
    }

    for key, value in defaults.items():
        settings.setdefault(key, value)
