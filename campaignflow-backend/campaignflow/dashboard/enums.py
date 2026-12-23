from django.db import models


class DashboardGrouping(models.TextChoices):
    DAY = "day", "Day"
    WEEK = "week", "Week"
    MONTH = "month", "Month"


class TaskBucket(models.TextChoices):
    ALL = "all", "All"
    OPEN = "open", "Open"
    OVERDUE = "overdue", "Overdue"
    UPCOMING = "upcoming", "Upcoming"
    CRITICAL = "critical", "Critical (current optimizer plan)"
    UNSCHEDULED = "unscheduled", "Unscheduled"


class ContentBucket(models.TextChoices):
    ALL = "all", "All"
    OVERDUE = "overdue", "Overdue"
    UPCOMING = "upcoming", "Upcoming"
    PUBLISHED = "published", "Published"
    UNSCHEDULED = "unscheduled", "Unscheduled"
