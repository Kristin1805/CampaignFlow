import uuid
from decimal import Decimal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import F, Q
from django.utils import timezone


class Campaign(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        PLANNING = "planning", "Planning"
        ACTIVE = "active", "Active"
        PAUSED = "paused", "Paused"
        COMPLETED = "completed", "Completed"
        CANCELLED = "cancelled", "Cancelled"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workspace = models.ForeignKey(
        "organization.Workspace", on_delete=models.CASCADE,
        related_name="campaigns", db_index=False,
    )

    client = models.ForeignKey(
        "clients.Client", on_delete=models.RESTRICT,
        related_name="campaigns", null=True, blank=True,
    )

    name = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    goal = models.TextField(blank=True)

    status = models.CharField(
        max_length=20, choices=Status.choices,
        default=Status.DRAFT,
    )

    starts_on = models.DateField(null=True, blank=True)
    ends_on = models.DateField(null=True, blank=True)
    launch_at = models.DateTimeField(null=True, blank=True)

    revision = models.PositiveBigIntegerField(default=0)

    budget_total = models.DecimalField(
        max_digits=12, decimal_places=2,
        null=True, blank=True,
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
        related_name="created_campaigns",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    is_archived = models.BooleanField(default=False)
    archived_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "id"]

        indexes = [
            models.Index(fields=['workspace', 'is_archived', 'status', '-created_at', 'id'], name='campaign_ws_status_date_idx'),
            models.Index(fields=["workspace", "is_archived", "status"], name="campaign_ws_status_idx",),
            models.Index(fields=["workspace", "is_archived", "-created_at", "id"], name="campaign_ws_history_idx",),
            models.Index(fields=["workspace", "client", "is_archived"], name="campaign_ws_client_idx",),
            models.Index(fields=["workspace", "launch_at"], name="campaign_ws_launch_idx",),
        ]

        constraints = [
            models.CheckConstraint(
                condition=(Q(starts_on__isnull=True) | Q(ends_on__isnull=True) | Q(ends_on__gte=F("starts_on"))),
                name="campaign_valid_date_range",
            ),
            models.CheckConstraint(
                condition=(Q(budget_total__isnull=True) | Q(budget_total__gte=0)),
                name="campaign_budget_nonnegative",
            ),
            models.CheckConstraint(
                condition=(Q(is_archived=False, archived_at__isnull=True) | Q(is_archived=True, archived_at__isnull=False)),
                name="campaign_archive_consistency",
            ),
            models.CheckConstraint(
                condition=Q(status__in=[
                    "draft", "planning", "active",
                    "paused", "completed", "cancelled",
                ]),
                name="campaign_valid_status",
            ),
        ]

    def validate_client_workspace(self, errors):
        if self.client_id is None:
            return

        try:
            client = self.client
        except models.ObjectDoesNotExist:
            return

        if client.workspace_id != self.workspace_id:
            errors["client"] = "Client must belong to the campaign workspace."

    def validate_date_range(self, errors):
        if self.starts_on and self.ends_on and self.starts_on > self.ends_on:
            errors["ends_on"] = "End date must be on or after start date."

    def validate_launch_date(self, errors):
        if self.launch_at is None:
            return

        if not timezone.is_aware(self.launch_at):
            errors["launch_at"] = "Launch datetime must be timezone-aware."
            return

        if not self.starts_on and not self.ends_on:
            return

        try:
            workspace_timezone = ZoneInfo(self.workspace.timezone)
            launch_date = timezone.localtime(
                self.launch_at, workspace_timezone,
            ).date()

        except models.ObjectDoesNotExist:
            return

        except (ZoneInfoNotFoundError, ValueError, TypeError):
            errors["launch_at"] = "Workspace timezone is invalid."
            return

        if self.starts_on and launch_date < self.starts_on:
            errors["launch_at"] = "Launch date cannot be before campaign start date."

        elif self.ends_on and launch_date > self.ends_on:
            errors["launch_at"] = "Launch date cannot be after campaign end date."

    def clean(self):
        super().clean()

        errors = {}

        self.validate_client_workspace(errors)
        self.validate_date_range(errors)
        self.validate_launch_date(errors)

        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return self.name
