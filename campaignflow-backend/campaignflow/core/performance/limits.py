from dataclasses import dataclass


@dataclass(frozen=True)
class TaskLimits:
    soft_time_limit: int
    time_limit: int

    def __post_init__(self):
        if not 0 < self.soft_time_limit < self.time_limit:
            raise ValueError("Invalid task time limits.")

    def as_kwargs(self):
        return {"soft_time_limit": self.soft_time_limit, "time_limit": self.time_limit}


EXPORT_LIMITS = TaskLimits(540, 600)
IMPORT_LIMITS = TaskLimits(540, 600)
REPORT_LIMITS = TaskLimits(540, 600)
MEDIA_LIMITS = TaskLimits(300, 360)
NOTIFICATION_LIMITS = TaskLimits(90, 120)
MAINTENANCE_LIMITS = TaskLimits(240, 300)
ANALYTICS_LIMITS = TaskLimits(240, 300)

DEFAULT_BATCH_SIZE = 500
MAX_BATCH_SIZE = 2000
DEFAULT_PAGE_SIZE = 50
MAX_PAGE_SIZE = 200
