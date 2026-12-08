import uuid
from django.conf import settings
from django.db import models
from django.db.models import Q

class Risk(models.TextChoices):
    LOW = "LOW", "Low"
    MEDIUM = "MEDIUM", "Medium"
    HIGH = "HIGH", "High"
    CRITICAL = "CRITICAL", "Critical"


class OptimizationRun(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    campaign = models.ForeignKey(
        "campaigns.Campaign", on_delete=models.CASCADE,
        related_name="optimization_runs", db_index=False,
    )

    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
        related_name="requested_optimization_runs",
    )

    input_json = models.JSONField(default=dict)
    output_json = models.JSONField(default=dict)
    feasible = models.BooleanField(default=False)
    makespan_hours = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    risk = models.CharField(max_length=10, choices=Risk.choices, blank=True)
    engine_version = models.CharField(max_length=100, blank=True)
    duration_ms = models.PositiveIntegerField(null=True, blank=True)
    campaign_revision = models.PositiveBigIntegerField()
    applied_campaign_revision = models.PositiveBigIntegerField(null=True, blank=True)
    applied_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]

        indexes = [
            models.Index(
                fields=["campaign", "-created_at", "-id"],
                name="opt_campaign_history_idx",
            ),
            models.Index(
                fields=["campaign", "-applied_at", "-created_at", "-id"],
                condition=Q(feasible=True, applied_at__isnull=False),
                name="opt_latest_applied_idx",
            ),
        ]

        constraints = [
            models.CheckConstraint(
                condition=Q(makespan_hours__isnull=True) | Q(makespan_hours__gte=0),
                name="opt_makespan_nonnegative",
            ),
            models.CheckConstraint(
                condition=Q(applied_at__isnull=True) | Q(feasible=True),
                name="opt_applied_feasible",
            ),
            models.CheckConstraint(
                condition=Q(risk__in=Risk.values) | Q(risk=""),
                name="opt_valid_risk",
            ),
            models.CheckConstraint(
                condition=(
                    Q(applied_campaign_revision__isnull=True)
                    | Q(applied_at__isnull=False)
                ),
                name="opt_applied_revision_state",
            ),
            models.CheckConstraint(
                condition=(
                    Q(applied_campaign_revision__isnull=True)
                    | Q(applied_campaign_revision__gt=models.F("campaign_revision"))
                ),
                name="opt_applied_revision_gt",
            ),
        ]

    def __str__(self):
        return f"Optimization run {self.id} for campaign {self.campaign_id}"
