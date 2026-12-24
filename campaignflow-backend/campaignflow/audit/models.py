import uuid

from django.contrib.postgres.fields import ArrayField
from django.db import models
from django.db.models import Q
from django.utils import timezone
from .enums import AuditAction, AuditSource


class ImmutableAuditQuerySet(models.QuerySet):
    def update(self, **kwargs):
        raise TypeError("Audit events are append-only.")

    def delete(self):
        raise TypeError("Audit events are append-only.")

    def bulk_update(self, objs, fields, batch_size=None):
        raise TypeError("Audit events are append-only.")


class AuditEvent(models.Model):
    """Historical identifiers are intentionally not foreign keys."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workspace_id = models.UUIDField()
    campaign_id = models.UUIDField(null=True, blank=True)
    client_id = models.UUIDField(null=True, blank=True)
    actor_id = models.UUIDField(null=True, blank=True)
    actor_member_id = models.UUIDField(null=True, blank=True)
    actor_role = models.CharField(max_length=20, blank=True, default="")
    request_id = models.UUIDField(null=True, blank=True)
    source = models.CharField(max_length=12, choices=AuditSource.choices)
    resource_type = models.CharField(max_length=64)
    resource_id = models.CharField(max_length=64)
    action = models.CharField(max_length=24, choices=AuditAction.choices)
    changed_fields = ArrayField(models.CharField(max_length=64), default=list, blank=True)
    before = models.JSONField(default=dict, blank=True)
    after = models.JSONField(default=dict, blank=True)
    occurred_at = models.DateTimeField(default=timezone.now, editable=False)
    schema_version = models.PositiveSmallIntegerField(default=1, editable=False)

    objects = ImmutableAuditQuerySet.as_manager()

    class Meta:
        ordering = ["-occurred_at", "-id"]
        indexes = [
            models.Index(fields=["workspace_id", "-occurred_at", "-id"], name="aud_ws_time_idx"),
            models.Index(fields=["workspace_id", "resource_type", "resource_id", "-occurred_at", "-id"], name="aud_ws_resource_idx"),
            models.Index(fields=["workspace_id", "action", "-occurred_at", "-id"], name="aud_ws_action_idx"),
            models.Index(fields=["workspace_id", "actor_id", "-occurred_at", "-id"], condition=Q(actor_id__isnull=False), name="aud_ws_actor_idx"),
            models.Index(fields=["workspace_id", "campaign_id", "-occurred_at", "-id"], condition=Q(campaign_id__isnull=False), name="aud_ws_campaign_idx"),
            models.Index(fields=["workspace_id", "client_id", "-occurred_at", "-id"], condition=Q(client_id__isnull=False), name="aud_ws_client_idx"),
            models.Index(fields=["workspace_id", "request_id", "-occurred_at", "-id"], condition=Q(request_id__isnull=False), name="aud_ws_request_idx"),
        ]
        constraints = [
            models.CheckConstraint(condition=Q(action__in=AuditAction.values), name="aud_action_valid"),
            models.CheckConstraint(condition=Q(source__in=AuditSource.values), name="aud_source_valid"),
            models.CheckConstraint(condition=Q(schema_version__gte=1), name="aud_schema_valid"),
            models.CheckConstraint(condition=~Q(resource_type="") & ~Q(resource_id=""), name="aud_resource_present"),
            models.CheckConstraint(condition=Q(actor_member_id__isnull=True) | Q(actor_id__isnull=False), name="aud_actor_member_valid"),
            models.CheckConstraint(condition=(Q(actor_member_id__isnull=True, actor_role="") | Q(actor_member_id__isnull=False, actor_role__in=["admin", "manager", "member", "guest"])), name="aud_actor_role_valid"),
        ]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise TypeError("Audit events are append-only.")
        if kwargs.get("force_update") or kwargs.get("update_fields"):
            raise TypeError("Audit events are append-only.")
        kwargs["force_insert"] = True
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise TypeError("Audit events are append-only.")
