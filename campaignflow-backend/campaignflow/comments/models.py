import uuid

from django.conf import settings
from django.core.exceptions import ObjectDoesNotExist, ValidationError
from django.core.validators import MaxLengthValidator
from django.db import models
from django.db.models import F, Q
from django.utils import timezone

from campaignflow.comments.constants import (
    COMMENT_ANCHOR_IDENTIFIER_MAX_LENGTH,
    COMMENT_ANCHOR_QUOTE_MAX_LENGTH,
    COMMENT_ANCHOR_SCHEMA_VERSION,
    COMMENT_BODY_MAX_LENGTH,
    COMMENT_CLIENT_VISIBLE_CONTENT_FIELDS,
    COMMENT_INITIAL_REVISION,
    COMMENT_REPLY_ORDERING,
    COMMENT_THREAD_ORDERING,
)
from campaignflow.comments.enums import (
    CommentAnchorType,
    CommentContentField,
    CommentTargetType,
    CommentThreadStatus,
    CommentVisibility,
)


class CommentHistoryQuerySet(models.QuerySet):
    """Runtime writes go through the service and locked model instances."""

    def update(self, **kwargs):
        raise ValidationError("Use the comment service to update comment records.")

    def bulk_update(self, objs, fields, batch_size=None):
        raise ValidationError("Bulk comment updates are not supported.")

    def bulk_create(self, objs, *args, **kwargs):
        raise ValidationError("Bulk comment creation is not supported.")

    def delete(self):
        raise ValidationError("Comment history cannot be physically deleted.")


class CommentHistoryModel(models.Model):
    """Protect identity and immutable anchor/scope fields from ordinary ORM writes.

    This is not a substitute for authorization, full_clean(), or the service's
    atomic transaction and row-lock protocol. It does not guard raw SQL.
    """

    objects = CommentHistoryQuerySet.as_manager()
    RUNTIME_UPDATE_FIELDS = frozenset()

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        if self._state.adding:
            kwargs["force_insert"] = True
        else:
            fields = kwargs.get("update_fields")
            if fields is None:
                raise ValidationError("Explicit update_fields are required.")

            fields = frozenset(fields)
            if (not fields <= self.RUNTIME_UPDATE_FIELDS
                    or not {"revision", "updated_at"} <= fields):
                raise ValidationError("Invalid comment update fields.")

        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("Comment history cannot be physically deleted.")


class CommentThread(CommentHistoryModel):
    """A discussion with an immutable target, revision, audience and anchor.

    A document thread identifies an immutable version, not a mutable live row.
    A content thread identifies the approval_revision. If submitted for review,
    approval_request provides the immutable full snapshot of that revision.

    Document table IDs and row IDs are stored as historical identifiers rather
    than foreign keys: later document edits/restorations may remove live rows.

    Text offsets use Python Unicode code-point offsets into the canonical plain
    text of the selected field, section or cell; end_offset is exclusive.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workspace = models.ForeignKey(
        "organization.Workspace", on_delete=models.PROTECT,
        related_name="comment_threads", db_index=False,
    )
    campaign = models.ForeignKey(
        "campaigns.Campaign", on_delete=models.PROTECT,
        related_name="comment_threads", db_index=False,
    )
    target_type = models.CharField(max_length=20, choices=CommentTargetType.choices)

    content_item = models.ForeignKey(
        "content.ContentItem", on_delete=models.PROTECT, null=True, blank=True,
        related_name="comment_threads", db_index=False,
    )
    content_revision = models.PositiveBigIntegerField(null=True, blank=True)

    document = models.ForeignKey(
        "documents.Document", on_delete=models.PROTECT, null=True, blank=True,
        related_name="comment_threads", db_index=False,
    )
    document_version = models.ForeignKey(
        "documents.DocumentVersion", on_delete=models.PROTECT, null=True, blank=True,
        related_name="comment_threads", db_index=False,
    )

    approval_request = models.ForeignKey(
        "approvals.ApprovalRequest", on_delete=models.PROTECT,
        null=True, blank=True, related_name="comment_threads", db_index=False,
    )
    visibility = models.CharField(
        max_length=20, choices=CommentVisibility.choices,
        default=CommentVisibility.INTERNAL,
    )
    anchor_type = models.CharField(
        max_length=30, choices=CommentAnchorType.choices,
        default=CommentAnchorType.GENERAL,
    )
    anchor_schema_version = models.PositiveSmallIntegerField(
        default=COMMENT_ANCHOR_SCHEMA_VERSION, editable=False,
    )

    content_field = models.CharField(
        max_length=30, choices=CommentContentField.choices, blank=True, default="",
    )
    section_id = models.CharField(
        max_length=COMMENT_ANCHOR_IDENTIFIER_MAX_LENGTH, blank=True, default="",
    )
    table_id = models.UUIDField(null=True, blank=True)
    row_id = models.UUIDField(null=True, blank=True)
    column_id = models.CharField(
        max_length=COMMENT_ANCHOR_IDENTIFIER_MAX_LENGTH, blank=True, default="",
    )

    start_offset = models.PositiveIntegerField(null=True, blank=True)
    end_offset = models.PositiveIntegerField(null=True, blank=True)
    quoted_text = models.CharField(
        max_length=COMMENT_ANCHOR_QUOTE_MAX_LENGTH, blank=True, default="",
    )

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
        related_name="created_comment_threads",
    )
    status = models.CharField(
        max_length=20, choices=CommentThreadStatus.choices,
        default=CommentThreadStatus.OPEN,
    )
    resolved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True,
        related_name="resolved_comment_threads",
    )
    resolved_at = models.DateTimeField(null=True, blank=True)
    revision = models.PositiveBigIntegerField(default=COMMENT_INITIAL_REVISION)
    created_at = models.DateTimeField(default=timezone.now, editable=False)
    updated_at = models.DateTimeField(auto_now=True)

    RUNTIME_UPDATE_FIELDS = frozenset({
        "status", "resolved_by", "resolved_by_id", "resolved_at",
        "revision", "updated_at",
    })

    class Meta:
        ordering = COMMENT_THREAD_ORDERING
        indexes = [
            models.Index(
                fields=["workspace", "status", "-created_at", "-id"],
                name="cmt_thread_ws_status_idx",
            ),
            models.Index(
                fields=["campaign", "-created_at", "-id"],
                name="cmt_thread_campaign_idx",
            ),
            models.Index(
                fields=["content_item", "content_revision", "-created_at", "-id"],
                name="cmt_thread_content_rev_idx",
            ),
            models.Index(
                fields=["document", "document_version", "-created_at", "-id"],
                name="cmt_thread_doc_version_idx",
            ),
            models.Index(
                fields=["approval_request", "visibility", "-created_at", "-id"],
                name="cmt_thread_approval_idx",
            ),
            models.Index(
                fields=["document_version", "status"],
                name="cmt_thread_version_status_idx",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(
                    target_type=CommentTargetType.CONTENT,
                    content_item__isnull=False,
                    content_revision__isnull=False,
                    content_revision__gte=1,
                    document__isnull=True,
                    document_version__isnull=True,
                ) | Q(
                    target_type=CommentTargetType.DOCUMENT,
                    content_item__isnull=True,
                    content_revision__isnull=True,
                    document__isnull=False,
                    document_version__isnull=False,
                ),
                name="cmt_thread_target_exclusive",
            ),
            models.CheckConstraint(
                condition=Q(visibility=CommentVisibility.INTERNAL) | Q(
                    visibility=CommentVisibility.CLIENT,
                    target_type=CommentTargetType.CONTENT,
                    approval_request__isnull=False,
                ),
                name="cmt_thread_visibility_valid",
            ),
            models.CheckConstraint(
                condition=Q(visibility=CommentVisibility.INTERNAL)
                | Q(content_field="")
                | Q(content_field__in=sorted(COMMENT_CLIENT_VISIBLE_CONTENT_FIELDS)),
                name="cmt_thread_client_field",
            ),
            models.CheckConstraint(
                condition=(
                    Q(
                        anchor_type=CommentAnchorType.GENERAL,
                        content_field="", section_id="",
                        table_id__isnull=True, row_id__isnull=True, column_id="",
                        start_offset__isnull=True, end_offset__isnull=True,
                        quoted_text="",
                    )
                    | Q(
                        anchor_type=CommentAnchorType.CONTENT_FIELD,
                        target_type=CommentTargetType.CONTENT,
                        content_field__in=CommentContentField.values,
                        section_id="", table_id__isnull=True,
                        row_id__isnull=True, column_id="",
                    )
                    | (
                        Q(
                            anchor_type=CommentAnchorType.DOCUMENT_SECTION,
                            target_type=CommentTargetType.DOCUMENT,
                            content_field="", table_id__isnull=True,
                            row_id__isnull=True, column_id="",
                        )
                        & ~Q(section_id="")
                    )
                    | (
                        Q(
                            anchor_type=CommentAnchorType.DOCUMENT_CELL,
                            target_type=CommentTargetType.DOCUMENT,
                            content_field="", table_id__isnull=False,
                            row_id__isnull=False,
                        )
                        & ~Q(section_id="") & ~Q(column_id="")
                    )
                ),
                name="cmt_thread_anchor_shape",
            ),
            models.CheckConstraint(
                condition=Q(
                    start_offset__isnull=True,
                    end_offset__isnull=True,
                    quoted_text="",
                ) | (
                    Q(
                        start_offset__isnull=False,
                        end_offset__isnull=False,
                        end_offset__gt=F("start_offset"),
                    )
                    & ~Q(quoted_text="")
                ),
                name="cmt_thread_range_shape",
            ),
            models.CheckConstraint(
                condition=Q(
                    status=CommentThreadStatus.OPEN,
                    resolved_by__isnull=True,
                    resolved_at__isnull=True,
                ) | Q(
                    status=CommentThreadStatus.RESOLVED,
                    resolved_by__isnull=False,
                    resolved_at__isnull=False,
                    resolved_at__gte=F("created_at"),
                ),
                name="cmt_thread_resolution_state",
            ),
            models.CheckConstraint(
                condition=Q(revision__gte=1),
                name="cmt_thread_revision_positive",
            ),
            models.CheckConstraint(
                condition=Q(anchor_schema_version__gte=1),
                name="cmt_thread_anchor_schema",
            ),
        ]

    @property
    def is_resolved(self):
        return self.status == CommentThreadStatus.RESOLVED

    def clean(self):
        super().clean()
        errors = {}

        self.validate_scope(errors)
        self.validate_anchor(errors)

        if errors:
            raise ValidationError(errors)

    def validate_scope(self, errors):
        campaign = None

        if self.campaign_id:
            try:
                campaign = self.campaign
            except ObjectDoesNotExist:
                errors["campaign"] = "Campaign does not exist."
            else:
                if campaign.workspace_id != self.workspace_id:
                    errors["campaign"] = "Campaign must belong to this workspace."
                elif campaign.client_id is not None:
                    try:
                        if campaign.client.workspace_id != self.workspace_id:
                            errors["campaign"] = "Campaign client must belong to this workspace."
                    except ObjectDoesNotExist:
                        errors["campaign"] = "Campaign client does not exist."

        if self.target_type == CommentTargetType.CONTENT:
            if not self.content_item_id:
                errors["content_item"] = "Content item is required."
            else:
                try:
                    item = self.content_item
                except ObjectDoesNotExist:
                    errors["content_item"] = "Content item does not exist."
                else:
                    if item.campaign_id != self.campaign_id:
                        errors["content_item"] = "Content item must belong to this campaign."
                    if (type(self.content_revision) is not int
                            or not 1 <= self.content_revision <= item.approval_revision):
                        errors["content_revision"] = "Invalid content revision."

            if self.document_id or self.document_version_id:
                errors["target_type"] = "Content threads cannot reference documents."

        elif self.target_type == CommentTargetType.DOCUMENT:
            if self.content_item_id or self.content_revision is not None:
                errors["target_type"] = "Document threads cannot reference content."

            if not self.document_id:
                errors["document"] = "Document is required."
            else:
                try:
                    document = self.document
                except ObjectDoesNotExist:
                    errors["document"] = "Document does not exist."
                else:
                    if document.campaign_id != self.campaign_id:
                        errors["document"] = "Document must belong to this campaign."

            if not self.document_version_id:
                errors["document_version"] = "Document version is required."
            else:
                try:
                    version = self.document_version
                except ObjectDoesNotExist:
                    errors["document_version"] = "Document version does not exist."
                else:
                    if version.document_id != self.document_id:
                        errors["document_version"] = "Version must belong to this document."

        if self.visibility == CommentVisibility.CLIENT:
            if self.target_type != CommentTargetType.CONTENT:
                errors["visibility"] = "Client document comments are not supported."
            if not self.approval_request_id:
                errors["approval_request"] = "Client comments require a submitted approval."
            if (self.content_field
                    and self.content_field not in COMMENT_CLIENT_VISIBLE_CONTENT_FIELDS):
                errors["content_field"] = "This field is not visible to clients."

        if not self.approval_request_id:
            return

        try:
            request = self.approval_request
        except ObjectDoesNotExist:
            errors["approval_request"] = "Approval request does not exist."
            return

        if (request.workspace_id != self.workspace_id
                or request.campaign_id != self.campaign_id
                or request.target_type != self.target_type):
            errors["approval_request"] = "Approval request belongs to a different target scope."
            return

        if (self.target_type == CommentTargetType.CONTENT
                and (request.content_item_id != self.content_item_id
                     or request.content_revision != self.content_revision)):
            errors["approval_request"] = "Approval request must reference this content revision."

        elif (self.target_type == CommentTargetType.DOCUMENT
                and (request.document_id != self.document_id
                     or request.document_version_id != self.document_version_id)):
            errors["approval_request"] = "Approval request must reference this document version."

        if self.visibility == CommentVisibility.CLIENT:
            if not request.client_id or campaign is None or campaign.client_id != request.client_id:
                errors["approval_request"] = "Approval request must belong to the campaign client."

    def validate_anchor(self, errors):
        # Shape checks also exist as database constraints. Exact section/row/
        # column existence and matching text are validated by the anchor service
        # against immutable reconstructed material before creation.
        if self.anchor_schema_version != COMMENT_ANCHOR_SCHEMA_VERSION:
            errors["anchor_schema_version"] = "Unsupported anchor schema version."

        for field in ("section_id", "column_id"):
            value = getattr(self, field)
            if value and (not isinstance(value, str) or not value.strip() or value != value.strip()):
                errors[field] = "Invalid anchor identifier."

        start, end = self.start_offset, self.end_offset
        if start is None and end is None:
            if self.quoted_text:
                errors["quoted_text"] = "Quoted text requires a text range."
        elif (
            type(start) is not int or type(end) is not int
            or start < 0 or end <= start
            or end - start > COMMENT_ANCHOR_QUOTE_MAX_LENGTH
        ):
            errors["end_offset"] = "Invalid text range."
        elif not isinstance(self.quoted_text, str) or len(self.quoted_text) != end - start:
            errors["quoted_text"] = "Quoted text must match the text range length."

    def __str__(self):
        return f"{self.target_type}: {self.id} ({self.status})"


class Comment(CommentHistoryModel):
    """Initial message or chronological reply within a thread.

    Visibility and anchor are inherited from the immutable thread. Deletion
    leaves a tombstone (the body is cleared); a deleted message cannot be edited
    or restored through the service. No message can move to another thread.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    thread = models.ForeignKey(
        CommentThread, on_delete=models.PROTECT, related_name="comments",
        db_index=False,
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
        related_name="authored_comments", db_index=False,
    )
    is_initial = models.BooleanField(default=False, editable=False)
    body = models.TextField(
        validators=[MaxLengthValidator(COMMENT_BODY_MAX_LENGTH)], blank=True,
    )
    edited_at = models.DateTimeField(null=True, blank=True)
    is_deleted = models.BooleanField(default=False)
    deleted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
        null=True, blank=True, related_name="deleted_comments",
    )
    deleted_at = models.DateTimeField(null=True, blank=True)

    revision = models.PositiveBigIntegerField(default=COMMENT_INITIAL_REVISION)
    created_at = models.DateTimeField(default=timezone.now, editable=False)
    updated_at = models.DateTimeField(auto_now=True)

    RUNTIME_UPDATE_FIELDS = frozenset({
        "body", "edited_at", "is_deleted", "deleted_by", "deleted_by_id",
        "deleted_at", "revision", "updated_at",
    })

    class Meta:
        ordering = COMMENT_REPLY_ORDERING
        indexes = [
            models.Index(
                fields=["thread", "created_at", "id"],
                name="cmt_msg_thread_created_idx",
            ),
            models.Index(
                fields=["author", "-created_at", "-id"],
                name="cmt_msg_author_created_idx",
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["thread"], condition=Q(is_initial=True),
                name="cmt_msg_unique_initial",
            ),
            models.CheckConstraint(
                condition=(
                    Q(is_deleted=False, deleted_at__isnull=True, deleted_by__isnull=True)
                    & ~Q(body="")
                ) | Q(
                    is_deleted=True, deleted_at__isnull=False,
                    deleted_by__isnull=False, body="",
                    deleted_at__gte=F("created_at"),
                ),
                name="cmt_msg_deletion_state",
            ),
            models.CheckConstraint(
                condition=Q(edited_at__isnull=True) | Q(edited_at__gte=F("created_at")),
                name="cmt_msg_edited_date",
            ),
            models.CheckConstraint(
                condition=Q(edited_at__isnull=True) | Q(deleted_at__isnull=True)
                | Q(deleted_at__gte=F("edited_at")),
                name="cmt_msg_delete_after_edit",
            ),
            models.CheckConstraint(
                condition=Q(revision__gte=1),
                name="cmt_msg_revision_positive",
            ),
        ]

    @property
    def workspace_id(self):
        return self.thread.workspace_id

    @property
    def is_edited(self):
        return self.edited_at is not None

    def clean(self):
        super().clean()
        errors = {}

        if not self.is_deleted and (
            not isinstance(self.body, str) or not self.body.strip()
        ):
            errors["body"] = "Comment cannot be empty."

        if self.is_deleted and self.body:
            errors["body"] = "Deleted comments must have an empty body."

        if self.is_initial and self.thread_id:
            try:
                thread = self.thread
            except ObjectDoesNotExist:
                errors["thread"] = "Thread does not exist."
            else:
                if thread.created_by_id != self.author_id:
                    errors["author"] = "Initial comment author must match the thread creator."

        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return f"Comment {self.id} in {self.thread_id}"