import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.db.models.functions import Lower

from .constants import UTM_MAX_NAME_LENGTH, UTM_MAX_URL_LENGTH
from .enums import UTMNamingConvention, UTMVersionAction


class ImmutableQuerySet(models.QuerySet):
    def update(self, **kwargs):
        raise TypeError("UTM history is append-only.")

    def delete(self):
        raise TypeError("UTM history is append-only.")

    def bulk_update(self, objs, fields, batch_size=None):
        raise TypeError("UTM history is append-only.")


class ImmutableRecord(models.Model):
    objects = ImmutableQuerySet.as_manager()

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise TypeError("UTM history is append-only.")
        kwargs["force_insert"] = True
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise TypeError("UTM history is append-only.")


class UTMTemplate(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workspace = models.ForeignKey("organization.Workspace", on_delete=models.PROTECT, related_name="utm_templates")
    name = models.CharField(max_length=UTM_MAX_NAME_LENGTH)
    description = models.TextField(blank=True, default="")
    parameters = models.JSONField(default=dict, blank=True)
    naming_convention = models.CharField(max_length=20, choices=UTMNamingConvention.choices, default=UTMNamingConvention.SLUG)
    revision = models.PositiveBigIntegerField(default=1)
    is_archived = models.BooleanField(default=False)
    archived_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_utm_templates")
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="updated_utm_templates")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name", "id"]
        constraints = [
            models.UniqueConstraint(Lower("name"), "workspace", name="utm_template_ws_name_uniq"),
            models.CheckConstraint(condition=Q(revision__gte=1), name="utm_template_rev_positive"),
            models.CheckConstraint(condition=Q(naming_convention__in=UTMNamingConvention.values), name="utm_template_naming_valid"),
            models.CheckConstraint(condition=Q(is_archived=False, archived_at__isnull=True) | Q(is_archived=True, archived_at__isnull=False), name="utm_template_archive_valid"),
        ]
        indexes = [models.Index(fields=["workspace", "is_archived", "name", "id"], name="utm_template_ws_list_idx")]


class UTMLink(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workspace = models.ForeignKey("organization.Workspace", on_delete=models.PROTECT, related_name="utm_links")
    campaign = models.ForeignKey("campaigns.Campaign", on_delete=models.PROTECT, related_name="utm_links")
    # Historical scope, not a mutable join through the campaign.
    client = models.ForeignKey("clients.Client", on_delete=models.PROTECT, related_name="utm_links", null=True, blank=True)
    content_item = models.ForeignKey("content.ContentItem", on_delete=models.PROTECT, related_name="utm_links", null=True, blank=True)
    template = models.ForeignKey(UTMTemplate, on_delete=models.PROTECT, related_name="utm_links", null=True, blank=True)
    template_revision = models.PositiveBigIntegerField(null=True, blank=True)
    name = models.CharField(max_length=UTM_MAX_NAME_LENGTH)
    destination_url = models.URLField(max_length=UTM_MAX_URL_LENGTH)
    tracking_url = models.URLField(max_length=UTM_MAX_URL_LENGTH)
    parameters = models.JSONField(default=dict)
    naming_convention = models.CharField(max_length=20, choices=UTMNamingConvention.choices)
    revision = models.PositiveBigIntegerField(default=1)
    is_archived = models.BooleanField(default=False)
    archived_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_utm_links")
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="updated_utm_links")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at", "-id"]
        constraints = [
            models.UniqueConstraint(fields=["content_item"], condition=Q(content_item__isnull=False), name="utm_link_content_uniq"),
            models.UniqueConstraint(Lower("name"), "campaign", condition=Q(content_item__isnull=True), name="utm_link_campaign_name_uniq"),
            models.CheckConstraint(condition=Q(revision__gte=1), name="utm_link_rev_positive"),
            models.CheckConstraint(condition=Q(naming_convention__in=UTMNamingConvention.values), name="utm_link_naming_valid"),
            models.CheckConstraint(condition=Q(template__isnull=True, template_revision__isnull=True) | Q(template__isnull=False, template_revision__gte=1, template_revision__isnull=False), name="utm_link_template_valid"),
            models.CheckConstraint(condition=Q(is_archived=False, archived_at__isnull=True) | Q(is_archived=True, archived_at__isnull=False), name="utm_link_archive_valid"),
        ]
        indexes = [
            models.Index(fields=["workspace", "is_archived", "-updated_at", "-id"], name="utm_link_ws_list_idx"),
            models.Index(fields=["workspace", "campaign", "-updated_at", "-id"], name="utm_link_campaign_list_idx"),
            models.Index(fields=["workspace", "client", "-updated_at", "-id"], name="utm_link_client_list_idx"),
        ]


class UTMLinkVersion(ImmutableRecord):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    link = models.ForeignKey(UTMLink, on_delete=models.PROTECT, related_name="versions")
    revision = models.PositiveBigIntegerField()
    action = models.CharField(max_length=20, choices=UTMVersionAction.choices)
    name = models.CharField(max_length=UTM_MAX_NAME_LENGTH)
    destination_url = models.URLField(max_length=UTM_MAX_URL_LENGTH)
    tracking_url = models.URLField(max_length=UTM_MAX_URL_LENGTH)
    parameters = models.JSONField(default=dict)
    naming_convention = models.CharField(max_length=20, choices=UTMNamingConvention.choices)
    template_id_snapshot = models.UUIDField(null=True, blank=True)
    template_revision = models.PositiveBigIntegerField(null=True, blank=True)
    is_archived = models.BooleanField(default=False)
    applied_content_revision = models.PositiveBigIntegerField(null=True, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_utm_versions")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-revision"]
        constraints = [
            models.UniqueConstraint(fields=["link", "revision"], name="utm_version_link_rev_uniq"),
            models.CheckConstraint(condition=Q(revision__gte=1), name="utm_version_rev_positive"),
            models.CheckConstraint(condition=Q(action__in=UTMVersionAction.values), name="utm_version_action_valid"),
            models.CheckConstraint(condition=Q(naming_convention__in=UTMNamingConvention.values), name="utm_version_naming_valid"),
        ]


class UTMBatchReceipt(ImmutableRecord):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workspace = models.ForeignKey("organization.Workspace", on_delete=models.PROTECT, related_name="utm_batch_receipts")
    requested_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="utm_batch_receipts")
    request_key = models.UUIDField()
    digest = models.CharField(max_length=64)
    version_ids = models.JSONField(default=list)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["workspace", "requested_by", "request_key"], name="utm_batch_request_uniq")]
        indexes = [models.Index(fields=["workspace", "-created_at"], name="utm_batch_ws_history_idx")]
