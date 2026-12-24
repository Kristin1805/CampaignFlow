import uuid

from django.db import models
from django.db.models import Q, F
from django.core.validators import MinValueValidator, MaxValueValidator
from django.utils import timezone
from .enums import Audience, AttemptStatus, DeliveryStatus, EmailMode, EventStatus, EventType, NotificationCategory, ResourceType


class NotificationEvent(models.Model):
    """Durable, transaction-local outbox. Payload contains IDs/statuses only."""

    id = models.BigAutoField(primary_key=True)
    workspace = models.ForeignKey("organization.Workspace", on_delete=models.CASCADE, related_name="notification_events", db_index=False)
    event_type = models.CharField(max_length=32, choices=EventType.choices)
    resource_type = models.CharField(max_length=24, choices=ResourceType.choices)
    resource_id = models.UUIDField()
    audience = models.CharField(max_length=20, choices=Audience.choices, default=Audience.INTERNAL)
    actor_id = models.UUIDField(null=True, blank=True)
    recipient_hint = models.UUIDField(null=True, blank=True)
    payload = models.JSONField(default=dict, blank=True)
    dedupe_key = models.CharField(max_length=64, unique=True, null=True, blank=True)
    status = models.CharField(max_length=12, choices=EventStatus.choices, default=EventStatus.PENDING)
    attempts = models.PositiveSmallIntegerField(default=0)
    available_at = models.DateTimeField(default=timezone.now)
    created_at = models.DateTimeField(default=timezone.now)
    processed_at = models.DateTimeField(null=True, blank=True)
    error_code = models.CharField(max_length=80, blank=True, default="")

    class Meta:
        indexes = [
            models.Index(fields=["available_at", "id"], condition=Q(status="pending"), name="ntf_event_pending_idx"),
            models.Index(fields=["workspace", "created_at"], name="ntf_event_ws_date_idx"),
            models.Index(fields=["processed_at", "id"], name="ntf_event_cleanup_idx"),
        ]
        constraints = [
            models.CheckConstraint(condition=Q(event_type__in=EventType.values), name="ntf_event_type_valid"),
            models.CheckConstraint(condition=Q(resource_type__in=ResourceType.values), name="ntf_resource_type_valid"),
            models.CheckConstraint(condition=Q(audience__in=Audience.values), name="ntf_audience_valid"),
            models.CheckConstraint(condition=Q(status__in=EventStatus.values), name="ntf_event_status_valid"),
            models.CheckConstraint(condition=Q(status="pending", processed_at__isnull=True) | Q(status__in=["done", "failed"], processed_at__isnull=False), name="ntf_event_processed_valid"),
        ]


class NotificationPreference(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    member = models.ForeignKey("organization.WorkspaceMember", on_delete=models.CASCADE, related_name="notification_preferences", db_index=False)
    category = models.CharField(max_length=24, choices=NotificationCategory.choices)
    in_app = models.BooleanField(default=True)
    email_mode = models.CharField(max_length=12, choices=EmailMode.choices, default=EmailMode.OFF)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["member", "category"], name="ntf_member_category_uniq"),
            models.CheckConstraint(condition=Q(category__in=NotificationCategory.values), name="ntf_pref_category_valid"),
            models.CheckConstraint(condition=Q(email_mode__in=["off", "immediate", "daily", "weekly"]), name="ntf_pref_email_mode_valid"),
        ]


class NotificationReminderSettings(models.Model):
    member = models.OneToOneField("organization.WorkspaceMember", primary_key=True, on_delete=models.CASCADE, related_name="notification_reminder_settings")
    enabled = models.BooleanField(default=True)
    first_hours = models.PositiveSmallIntegerField(default=24, validators=[MinValueValidator(1), MaxValueValidator(168)])
    second_hours = models.PositiveSmallIntegerField(default=2, null=True, blank=True, validators=[MinValueValidator(1), MaxValueValidator(168)])
    overdue = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(first_hours__gte=1, first_hours__lte=168), name="ntf_reminder_first_valid"),
            models.CheckConstraint(condition=Q(second_hours__isnull=True) | Q(second_hours__gte=1, second_hours__lt=F("first_hours")), name="ntf_reminder_second_valid"),
        ]


class EmailDelivery(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workspace = models.ForeignKey("organization.Workspace", on_delete=models.CASCADE, related_name="notification_deliveries", db_index=False)
    member = models.ForeignKey("organization.WorkspaceMember", on_delete=models.CASCADE, related_name="notification_deliveries", null=True, blank=True)
    invitation = models.ForeignKey("organization.WorkspaceInvitation", on_delete=models.CASCADE, related_name="notification_deliveries", null=True, blank=True)
    mode = models.CharField(max_length=12, choices=EmailMode.choices)
    dedupe_key = models.CharField(max_length=64, unique=True)
    status = models.CharField(max_length=12, choices=DeliveryStatus.choices, default=DeliveryStatus.PENDING)
    due_at = models.DateTimeField()
    available_at = models.DateTimeField()
    attempts = models.PositiveSmallIntegerField(default=0)
    claim_id = models.UUIDField(null=True, blank=True)
    lease_until = models.DateTimeField(null=True, blank=True)
    encrypted_token = models.TextField(blank=True, default="", editable=False)
    error_code = models.CharField(max_length=80, blank=True, default="")
    created_at = models.DateTimeField(default=timezone.now)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        indexes = [
            models.Index(fields=["available_at", "id"], condition=Q(status="pending"), name="ntf_mail_pending_idx"),
            models.Index(fields=["lease_until", "id"], condition=Q(status="sending"), name="ntf_mail_lease_idx"),
            models.Index(fields=["workspace", "created_at"], name="ntf_mail_ws_date_idx"),
            models.Index(fields=["finished_at", "id"], name="ntf_mail_cleanup_idx"),
        ]
        constraints = [
            models.CheckConstraint(condition=Q(mode="invitation", invitation__isnull=False, member__isnull=True) | Q(mode__in=["immediate", "daily", "weekly"], invitation__isnull=True, member__isnull=False), name="ntf_mail_recipient_valid"),
            models.CheckConstraint(condition=Q(status__in=DeliveryStatus.values), name="ntf_mail_status_valid"),
            models.CheckConstraint(condition=Q(status="sending", claim_id__isnull=False, lease_until__isnull=False) | (~Q(status="sending") & Q(claim_id__isnull=True, lease_until__isnull=True)), name="ntf_mail_claim_valid"),
            models.CheckConstraint(condition=Q(status__in=["pending", "sending"], finished_at__isnull=True) | Q(status__in=["sent", "failed", "suppressed", "uncertain"], finished_at__isnull=False), name="ntf_mail_finished_valid"),
            models.CheckConstraint(condition=Q(mode="invitation", status__in=["pending", "sending"]) | Q(encrypted_token=""), name="ntf_mail_secret_valid"),
        ]


class Notification(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    event = models.ForeignKey("notifications.NotificationEvent", on_delete=models.CASCADE, related_name="notifications")
    recipient = models.ForeignKey("organization.WorkspaceMember", on_delete=models.CASCADE, related_name="notifications", db_index=False)
    category = models.CharField(max_length=24, choices=NotificationCategory.choices)
    in_app = models.BooleanField(default=True)
    email_delivery = models.ForeignKey("notifications.EmailDelivery", on_delete=models.SET_NULL, null=True, blank=True, related_name="notifications")
    created_at = models.DateTimeField(default=timezone.now)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["recipient", "-created_at", "-id"], condition=Q(in_app=True), name="ntf_inbox_member_idx"),
            models.Index(fields=["recipient", "-created_at", "-id"], condition=Q(in_app=True, read_at__isnull=True), name="ntf_unread_member_idx"),
            models.Index(fields=["created_at", "id"], name="ntf_inbox_cleanup_idx"),
        ]
        constraints = [
            models.UniqueConstraint(fields=["event", "recipient"], name="ntf_event_recipient_uniq"),
            models.CheckConstraint(condition=Q(category__in=NotificationCategory.values), name="ntf_inbox_category_valid"),
            models.CheckConstraint(condition=Q(read_at__isnull=True) | Q(read_at__gte=F("created_at")), name="ntf_read_date_valid"),
        ]


class EmailAttempt(models.Model):
    id = models.BigAutoField(primary_key=True)
    delivery = models.ForeignKey("notifications.EmailDelivery", on_delete=models.CASCADE, related_name="attempt_history")
    number = models.PositiveSmallIntegerField()
    claim_id = models.UUIDField(unique=True)
    status = models.CharField(max_length=12, choices=AttemptStatus.choices, default=AttemptStatus.STARTED)
    started_at = models.DateTimeField(default=timezone.now)
    finished_at = models.DateTimeField(null=True, blank=True)
    error_code = models.CharField(max_length=80, blank=True, default="")

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["delivery", "number"], name="ntf_mail_attempt_uniq"),
            models.CheckConstraint(condition=Q(status__in=AttemptStatus.values), name="ntf_attempt_status_valid"),
            models.CheckConstraint(condition=Q(status="started", finished_at__isnull=True) | (~Q(status="started") & Q(finished_at__isnull=False)), name="ntf_attempt_end_valid"),
        ]


class ReminderCursor(models.Model):
    kind = models.CharField(max_length=24, primary_key=True)
    last_id = models.UUIDField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)
