from celery import Task
from celery.exceptions import SoftTimeLimitExceeded
from django.db import close_old_connections
from time import perf_counter
import logging

logger = logging.getLogger("campaignflow.performance.celery")


class PerformanceTask(Task):
    abstract = True

    def __call__(self, *args, **kwargs):
        close_old_connections()
        started_at = perf_counter()
        status = "success"

        try:
            return super().__call__(*args, **kwargs)
        except SoftTimeLimitExceeded:
            status = "timeout"
            raise
        except Exception:
            status = "failed"
            raise
        finally:
            close_old_connections()
            logger.info("background_task_finished", extra={"task_name": self.name, "task_id": self.request.id, "duration_ms": round((perf_counter() - started_at) * 1000, 2), "task_status": status})