from collections.abc import Mapping

from rest_framework import serializers as s

from .constants import (
    COMMENT_ANCHOR_IDENTIFIER_MAX_LENGTH, COMMENT_ANCHOR_QUOTE_MAX_LENGTH,
    COMMENT_BODY_MAX_LENGTH, COMMENT_MAX_PAGE_SIZE,
)
from .enums import (
    CommentAnchorType, CommentContentField, CommentTargetType,
    CommentThreadStatus, CommentVisibility,
)
from .validators import CommentInputValidator


class StrictSerializer(s.Serializer):
    def to_internal_value(self, data):
        if not isinstance(data, Mapping) or any(not isinstance(key, str) for key in data):
            raise s.ValidationError("Expected an object.")
        unknown = set(data) - set(self.fields)
        if unknown:
            raise s.ValidationError({key: "Unknown field." for key in sorted(unknown)})
        return super().to_internal_value(data)


class StrictTextField(s.CharField):
    """Do not silently coerce numeric/boolean JSON values to text."""
    def to_internal_value(self, data):
        if not isinstance(data, str):
            raise s.ValidationError("Expected a string.")
        return super().to_internal_value(data)


class CommentAnchorInputSerializer(StrictSerializer):
    anchor_type = s.ChoiceField(choices=CommentAnchorType.choices, required=False, default=CommentAnchorType.GENERAL)
    content_field = s.ChoiceField(choices=CommentContentField.choices, required=False, allow_blank=True, default="")
    section_id = StrictTextField(max_length=COMMENT_ANCHOR_IDENTIFIER_MAX_LENGTH, required=False, allow_blank=True, trim_whitespace=False, default="")
    table_id = s.UUIDField(required=False, allow_null=True, default=None)
    row_id = s.UUIDField(required=False, allow_null=True, default=None)
    column_id = StrictTextField(max_length=COMMENT_ANCHOR_IDENTIFIER_MAX_LENGTH, required=False, allow_blank=True, trim_whitespace=False, default="")
    start_offset = s.IntegerField(required=False, allow_null=True, min_value=0, max_value=CommentInputValidator.INT_MAX, default=None)
    end_offset = s.IntegerField(required=False, allow_null=True, min_value=1, max_value=CommentInputValidator.INT_MAX, default=None)
    quoted_text = StrictTextField(max_length=COMMENT_ANCHOR_QUOTE_MAX_LENGTH, required=False, allow_blank=True, trim_whitespace=False, default="")


class CommentThreadCreateInputSerializer(StrictSerializer):
    target_type = s.ChoiceField(choices=CommentTargetType.choices)
    content_item_id = s.UUIDField(required=False, allow_null=True)
    content_revision = s.IntegerField(required=False, allow_null=True, min_value=1, max_value=CommentInputValidator.BIGINT_MAX)
    document_id = s.UUIDField(required=False, allow_null=True)
    document_version_id = s.UUIDField(required=False, allow_null=True)
    approval_request_id = s.UUIDField(required=False, allow_null=True)
    visibility = s.ChoiceField(choices=CommentVisibility.choices, required=False, default=CommentVisibility.INTERNAL)
    anchor = CommentAnchorInputSerializer(required=False, default=dict)
    body = StrictTextField(max_length=COMMENT_BODY_MAX_LENGTH, trim_whitespace=False)


class CommentReplyInputSerializer(StrictSerializer):
    body = StrictTextField(max_length=COMMENT_BODY_MAX_LENGTH, trim_whitespace=False)


class CommentRevisionInputSerializer(StrictSerializer):
    expected_revision = s.IntegerField(min_value=1, max_value=CommentInputValidator.BIGINT_MAX)


class CommentEditInputSerializer(CommentRevisionInputSerializer):
    body = StrictTextField(max_length=COMMENT_BODY_MAX_LENGTH, trim_whitespace=False)


class CommentPaginationQuerySerializer(StrictSerializer):
    page = s.IntegerField(required=False, min_value=1)
    page_size = s.IntegerField(required=False, min_value=1, max_value=COMMENT_MAX_PAGE_SIZE)


class CommentThreadFilterSerializer(StrictSerializer):
    campaign_id = s.UUIDField(required=False)
    target_type = s.ChoiceField(choices=CommentTargetType.choices, required=False)
    content_item_id = s.UUIDField(required=False)
    content_revision = s.IntegerField(required=False, min_value=1, max_value=CommentInputValidator.BIGINT_MAX)
    document_id = s.UUIDField(required=False)
    document_version_id = s.UUIDField(required=False)
    approval_request_id = s.UUIDField(required=False)
    anchor_type = s.ChoiceField(choices=CommentAnchorType.choices, required=False)
    visibility = s.ChoiceField(choices=CommentVisibility.choices, required=False)
    status = s.ChoiceField(choices=CommentThreadStatus.choices, required=False)
    is_outdated = s.BooleanField(required=False)
    include_archived = s.BooleanField(required=False, default=False)

    def validate(self, attrs):
        content_filter = "content_item_id" in attrs or "content_revision" in attrs
        doc_filter = "document_id" in attrs or "document_version_id" in attrs
        if content_filter and doc_filter:
            raise s.ValidationError("Content and document filters cannot be combined.")
        if content_filter and attrs.get("target_type") == CommentTargetType.DOCUMENT:
            raise s.ValidationError({"target_type": "Content filters require a content target."})
        if doc_filter and attrs.get("target_type") == CommentTargetType.CONTENT:
            raise s.ValidationError({"target_type": "Document filters require a document target."})
        return attrs


class CommentThreadListQuerySerializer(CommentThreadFilterSerializer):
    page = s.IntegerField(required=False, min_value=1)
    page_size = s.IntegerField(required=False, min_value=1, max_value=COMMENT_MAX_PAGE_SIZE)


class CommentAnchorOutputSerializer(s.Serializer):
    anchor_type = s.CharField(read_only=True)
    anchor_schema_version = s.IntegerField(read_only=True)
    content_field = s.CharField(read_only=True)
    section_id = s.CharField(read_only=True)
    table_id = s.UUIDField(read_only=True, allow_null=True)
    row_id = s.UUIDField(read_only=True, allow_null=True)
    column_id = s.CharField(read_only=True)
    start_offset = s.IntegerField(read_only=True, allow_null=True)
    end_offset = s.IntegerField(read_only=True, allow_null=True)
    quoted_text = s.CharField(read_only=True)


class CommentThreadOutputSerializer(s.Serializer):
    id = s.UUIDField(read_only=True)
    workspace_id = s.UUIDField(read_only=True)
    campaign_id = s.UUIDField(read_only=True)
    target_type = s.CharField(read_only=True)
    content_item_id = s.UUIDField(read_only=True, allow_null=True)
    content_revision = s.IntegerField(read_only=True, allow_null=True)
    document_id = s.UUIDField(read_only=True, allow_null=True)
    document_version_id = s.UUIDField(read_only=True, allow_null=True)
    approval_request_id = s.UUIDField(read_only=True, allow_null=True)
    visibility = s.CharField(read_only=True)
    anchor = CommentAnchorOutputSerializer(source="*", read_only=True)
    status = s.CharField(read_only=True)
    created_by_id = s.ReadOnlyField()
    resolved_by_id = s.ReadOnlyField()
    resolved_at = s.DateTimeField(read_only=True, allow_null=True)
    revision = s.IntegerField(read_only=True)
    created_at = s.DateTimeField(read_only=True)
    updated_at = s.DateTimeField(read_only=True)
    is_outdated = s.BooleanField(read_only=True, allow_null=True)
    is_archived_target = s.BooleanField(read_only=True)
    message_count = s.IntegerField(read_only=True)
    active_comment_count = s.IntegerField(read_only=True)


class CommentOutputSerializer(s.Serializer):
    id = s.UUIDField(read_only=True)
    thread_id = s.UUIDField(read_only=True)
    author_id = s.ReadOnlyField()
    is_initial = s.BooleanField(read_only=True)
    body = s.SerializerMethodField()
    is_deleted = s.BooleanField(read_only=True)
    deleted_by_id = s.ReadOnlyField()
    deleted_at = s.DateTimeField(read_only=True, allow_null=True)
    edited_at = s.DateTimeField(read_only=True, allow_null=True)
    revision = s.IntegerField(read_only=True)
    created_at = s.DateTimeField(read_only=True)
    updated_at = s.DateTimeField(read_only=True)

    @staticmethod
    def get_body(obj):
        # Defense in depth: never expose a deleted body, even if a legacy
        # record failed to clear it.
        return "" if obj.is_deleted else obj.body


class CommentSummaryOutputSerializer(s.Serializer):
    total_threads = s.IntegerField(read_only=True)
    open_threads = s.IntegerField(read_only=True)
    resolved_threads = s.IntegerField(read_only=True)
    outdated_threads = s.IntegerField(read_only=True)
    current_threads = s.IntegerField(read_only=True)
    unknown_freshness_threads = s.IntegerField(read_only=True)
    total_comments = s.IntegerField(read_only=True)
    active_comments = s.IntegerField(read_only=True)