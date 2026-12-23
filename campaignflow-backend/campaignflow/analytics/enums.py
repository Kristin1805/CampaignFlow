from django.db import models


class ExpenseKind(models.TextChoices):
    ADVERTISING = "advertising", "Advertising"
    OTHER = "other", "Non-labor expense"
    EXTERNAL_LABOR = "external_labor", "External labor or non-task overhead"


class PerformanceGrain(models.TextChoices):
    CAMPAIGN = "campaign", "Campaign"
    PLATFORM = "platform", "Platform"
    CONTENT = "content", "Content item"
    UTM = "utm", "UTM link version"


class RevisionTarget(models.TextChoices):
    BUDGET = "budget", "Campaign budget"
    EXPENSE = "expense", "Expense"
    CATEGORY = "category", "Expense category"
    LABOR = "labor", "Task labor cost"
    PERFORMANCE = "performance", "Performance record"


class RevisionAction(models.TextChoices):
    CREATED = "created", "Created"
    UPDATED = "updated", "Updated"
    ARCHIVED = "archived", "Archived"
    RESTORED = "restored", "Restored"
    BASELINE = "baseline", "Baseline captured"
