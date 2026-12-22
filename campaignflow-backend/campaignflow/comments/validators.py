from collections.abc import Mapping
from uuid import UUID

from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework.exceptions import ValidationError

from campaignflow.approvals.snapshots import ContentApprovalSnapshotService
from campaignflow.documents.rich_text import RichTextContent
from campaignflow.documents.versioning import DocumentVersionService

from .constants import (
    COMMENT_ANCHOR_IDENTIFIER_MAX_LENGTH, COMMENT_ANCHOR_QUOTE_MAX_LENGTH,
    COMMENT_ANCHOR_SCHEMA_VERSION, COMMENT_BODY_MAX_LENGTH,
    COMMENT_CLIENT_VISIBLE_CONTENT_FIELDS,
)
from .enums import CommentAnchorType, CommentContentField, CommentTargetType, CommentVisibility


class CommentInputValidator:
    CREATE_FIELDS = frozenset({
        "target_type", "content_item_id", "content_revision", "document_id",
        "document_version_id", "approval_request_id", "visibility", "anchor", "body",
    })
    ANCHOR_FIELDS = frozenset({
        "anchor_type", "content_field", "section_id", "table_id", "row_id",
        "column_id", "start_offset", "end_offset", "quoted_text",
    })
    BIGINT_MAX = 2 ** 63 - 1
    INT_MAX = 2 ** 31 - 1

    @staticmethod
    def validate_fields(data, *, allowed_fields):
        if not isinstance(data, Mapping) or any(not isinstance(key, str) for key in data):
            raise ValidationError("Expected an object with string field names.")
        unknown = set(data) - allowed_fields
        if unknown:
            raise ValidationError({key: "Unsupported field." for key in sorted(unknown)})

    @staticmethod
    def uuid(value, *, field, required=False):
        if value is None:
            if required:
                raise ValidationError({field: "This field is required."})
            return None
        try:
            return value if isinstance(value, UUID) else UUID(str(value))
        except (ValueError, TypeError, AttributeError) as exc:
            raise ValidationError({field: "Expected a UUID."}) from exc

    @classmethod
    def revision(cls, value, *, field):
        if type(value) is not int or not 1 <= value <= cls.BIGINT_MAX:
            raise ValidationError({field: "Expected a positive revision number."})
        return value

    @staticmethod
    def text(value, *, field, max_length, trim=False, allow_blank=False):
        if not isinstance(value, str):
            raise ValidationError({field: "Expected a string."})
        # Bound raw input, not only the normalized value.
        if len(value) > max_length:
            raise ValidationError({field: f"At most {max_length} characters are allowed."})
        if "\x00" in value:
            raise ValidationError({field: "NUL characters are not allowed."})
        try:
            value.encode("utf-8")
        except UnicodeEncodeError as exc:
            raise ValidationError({field: "Invalid Unicode text."}) from exc
        result = value.strip() if trim else value
        if not allow_blank and not result.strip():
            raise ValidationError({field: "This field cannot be blank."})
        return result

    @classmethod
    def body(cls, value):
        return cls.text(value, field="body", max_length=COMMENT_BODY_MAX_LENGTH, trim=True)

    @classmethod
    def identifier(cls, value, *, field):
        value = cls.text(value, field=field, max_length=COMMENT_ANCHOR_IDENTIFIER_MAX_LENGTH, allow_blank=True)
        if value and (not value.strip() or value != value.strip()):
            raise ValidationError({field: "Invalid identifier whitespace."})
        return value

    @classmethod
    def validate_anchor(cls, *, data, target_type, visibility):
        cls.validate_fields(data, allowed_fields=cls.ANCHOR_FIELDS)
        anchor_type = data.get("anchor_type", CommentAnchorType.GENERAL)
        if anchor_type not in CommentAnchorType.values:
            raise ValidationError({"anchor_type": "Unsupported anchor type."})

        content_field = data.get("content_field", "")
        if content_field and content_field not in CommentContentField.values:
            raise ValidationError({"content_field": "Unsupported content field."})
        if not isinstance(content_field, str):
            raise ValidationError({"content_field": "Expected a string."})

        section_id = cls.identifier(data.get("section_id", ""), field="section_id")
        column_id = cls.identifier(data.get("column_id", ""), field="column_id")
        table_id = cls.uuid(data.get("table_id"), field="table_id")
        row_id = cls.uuid(data.get("row_id"), field="row_id")

        start = data.get("start_offset")
        end = data.get("end_offset")
        quote = cls.text(
            data.get("quoted_text", ""), field="quoted_text",
            max_length=COMMENT_ANCHOR_QUOTE_MAX_LENGTH, allow_blank=True,
        )
        has_range = start is not None or end is not None

        if has_range:
            if (type(start) is not int or type(end) is not int
                    or start < 0 or end <= start or end > cls.INT_MAX
                    or end - start > COMMENT_ANCHOR_QUOTE_MAX_LENGTH):
                raise ValidationError({"end_offset": "Invalid or oversized text range."})
            if len(quote) != end - start:
                raise ValidationError({"quoted_text": "Quoted text must match range length."})
        elif quote:
            raise ValidationError({"quoted_text": "Quoted text requires a text range."})

        if anchor_type == CommentAnchorType.GENERAL:
            if content_field or section_id or column_id or table_id or row_id or has_range:
                raise ValidationError({"anchor": "General comments cannot contain anchor coordinates."})
        elif anchor_type == CommentAnchorType.CONTENT_FIELD:
            if target_type != CommentTargetType.CONTENT or not content_field or section_id or column_id or table_id or row_id:
                raise ValidationError({"anchor": "A content field is required without document coordinates."})
            if visibility == CommentVisibility.CLIENT and content_field not in COMMENT_CLIENT_VISIBLE_CONTENT_FIELDS:
                raise ValidationError({"content_field": "This field is not visible to clients."})
        elif anchor_type == CommentAnchorType.DOCUMENT_SECTION:
            if target_type != CommentTargetType.DOCUMENT or not section_id or content_field or column_id or table_id or row_id:
                raise ValidationError({"anchor": "A document section is required without cell coordinates."})
        elif anchor_type == CommentAnchorType.DOCUMENT_CELL:
            if target_type != CommentTargetType.DOCUMENT or not section_id or not table_id or not row_id or not column_id or content_field:
                raise ValidationError({"anchor": "Section, table, row and column identifiers are required."})

        return {
            "anchor_type": anchor_type, "anchor_schema_version": COMMENT_ANCHOR_SCHEMA_VERSION,
            "content_field": content_field, "section_id": section_id, "table_id": table_id,
            "row_id": row_id, "column_id": column_id, "start_offset": start,
            "end_offset": end, "quoted_text": quote,
        }

    @classmethod
    def validate_create(cls, data):
        cls.validate_fields(data, allowed_fields=cls.CREATE_FIELDS)
        target_type = data.get("target_type")
        if target_type not in CommentTargetType.values:
            raise ValidationError({"target_type": "Unsupported target type."})
        visibility = data.get("visibility", CommentVisibility.INTERNAL)
        if visibility not in CommentVisibility.values:
            raise ValidationError({"visibility": "Unsupported visibility."})

        content_id = cls.uuid(data.get("content_item_id"), field="content_item_id")
        document_id = cls.uuid(data.get("document_id"), field="document_id")
        document_version_id = cls.uuid(data.get("document_version_id"), field="document_version_id")
        request_id = cls.uuid(data.get("approval_request_id"), field="approval_request_id")
        revision = data.get("content_revision")

        if target_type == CommentTargetType.CONTENT:
            if content_id is None or document_id is not None or document_version_id is not None:
                raise ValidationError({"target_type": "Specify only a content item and its revision."})
            revision = cls.revision(revision, field="content_revision")
        elif document_id is None or document_version_id is None or content_id is not None or revision is not None:
            raise ValidationError({"target_type": "Specify only a document and its immutable version."})

        if visibility == CommentVisibility.CLIENT and (target_type != CommentTargetType.CONTENT or request_id is None):
            raise ValidationError({"visibility": "Client comments require a content approval request."})

        return {
            "target_type": target_type, "visibility": visibility, "content_item_id": content_id,
            "content_revision": revision, "document_id": document_id,
            "document_version_id": document_version_id, "approval_request_id": request_id,
            "body": cls.body(data.get("body")),
            "anchor": cls.validate_anchor(data=data.get("anchor", {}), target_type=target_type, visibility=visibility),
        }

    @staticmethod
    def validate_model(instance):
        try:
            instance.full_clean()
        except DjangoValidationError as exc:
            raise ValidationError(exc.message_dict if hasattr(exc, "message_dict") else exc.messages) from exc


class CommentAnchorValidator:
    """Validate an anchor once, against authorized, exactly identified material.

    The caller holds the shared target lock. A general document comment does
    not require reconstructing a potentially large document. For a selected
    document section or cell, reconstruct once using the existing bounded
    versioning engine. Never consult a live cell for a historical version.
    """

    @staticmethod
    def validate_approval_scope(*, request, target, data):
        if request is None:
            return
        if (
            request.workspace_id != target.campaign.workspace_id
            or request.campaign_id != target.campaign_id
            or request.client_id != target.campaign.client_id
            or request.target_type != data["target_type"]
        ):
            raise ValidationError({"approval_request_id": "Approval does not match the target."})
        if data["target_type"] == CommentTargetType.CONTENT:
            if request.content_item_id != target.pk or request.content_revision != data["content_revision"]:
                raise ValidationError({"approval_request_id": "Approval does not match the content revision."})
        elif request.document_id != target.pk or request.document_version_id != data["document_version_id"]:
            raise ValidationError({"approval_request_id": "Approval does not match the document version."})

    @staticmethod
    def get_plain_text(value):
        if isinstance(value, str):
            return value
        if isinstance(value, dict) and value.get("type") == "doc":
            try:
                return RichTextContent.to_plain_text(value)
            except DjangoValidationError as exc:
                raise ValidationError({"anchor": "Invalid rich-text material."}) from exc
        raise ValidationError({"anchor": "Text ranges are only supported on plain text or rich-text values."})

    @classmethod
    def validate_quote(cls, *, anchor, value):
        if anchor["start_offset"] is None:
            return
        text = cls.get_plain_text(value)
        start, end = anchor["start_offset"], anchor["end_offset"]
        if end > len(text) or text[start:end] != anchor["quoted_text"]:
            raise ValidationError({"quoted_text": "Selection no longer matches the specified material."})
        # Only the verified original text is persisted.
        anchor["quoted_text"] = text[start:end]

    @classmethod
    def validate_content(cls, *, target, request, data, anchor):
        if request is None:
            # There is no independent historical draft store in Content.
            # Unsubmitted comments may only be anchored to the current revision.
            if target.approval_revision != data["content_revision"]:
                raise ValidationError({"content_revision": "Content revision has changed. Refresh and retry."})
            material = None
        elif data["visibility"] == CommentVisibility.CLIENT:
            material = ContentApprovalSnapshotService.get_client_snapshot(approval_request=request)
        else:
            material = ContentApprovalSnapshotService.get_internal_snapshot(approval_request=request)

        if anchor["anchor_type"] == CommentAnchorType.GENERAL:
            return anchor

        field = anchor["content_field"]
        if material is not None:
            if field not in material:
                raise ValidationError({"content_field": "Field is absent from the submitted material."})
            value = material[field]
        else:
            value = getattr(target, field)

        cls.validate_quote(anchor=anchor, value=value)
        return anchor

    @staticmethod
    def get_section(*, state, section_id):
        sections = state["structure"].get("sections", [])
        section = next((section for section in sections if section["id"] == section_id), None)
        if section is None:
            raise ValidationError({"section_id": "Section is absent from this document version."})
        return section

    @classmethod
    def get_document_cell(cls, *, state, anchor):
        table = state["tables"].get(str(anchor["table_id"]))
        if table is None or table["section_id"] != anchor["section_id"]:
            raise ValidationError({"table_id": "Table is absent from this section/version."})
        row = table["rows"].get(str(anchor["row_id"]))
        if row is None:
            raise ValidationError({"row_id": "Row is absent from this table/version."})
        column = next((col for col in table["columns"] if col["id"] == anchor["column_id"]), None)
        if column is None:
            raise ValidationError({"column_id": "Column is absent from this table/version."})
        return row["values"].get(anchor["column_id"], column.get("default"))

    @classmethod
    def validate_document(cls, *, workspace, target, version, anchor):
        if version.document_id != target.pk:
            raise ValidationError({"document_version_id": "Version is not part of this document."})
        DocumentVersionService.check_schema(version)
        if anchor["anchor_type"] == CommentAnchorType.GENERAL:
            return anchor

        state = DocumentVersionService.reconstruct(
            workspace=workspace, document_id=target.pk, version_id=version.pk,
        )
        section = cls.get_section(state=state, section_id=anchor["section_id"])
        if anchor["anchor_type"] == CommentAnchorType.DOCUMENT_CELL:
            value = cls.get_document_cell(state=state, anchor=anchor)
        else:
            # Whole-section comments need only the schema section to exist.
            # Text selection is allowed only for a textual section value.
            value = state["content"].get(section["id"])

        cls.validate_quote(anchor=anchor, value=value)
        return anchor

    @classmethod
    def validate(cls, *, workspace, target, request, version, data):
        cls.validate_approval_scope(request=request, target=target, data=data)
        anchor = dict(data["anchor"])
        if data["target_type"] == CommentTargetType.CONTENT:
            return cls.validate_content(target=target, request=request, data=data, anchor=anchor)
        return cls.validate_document(workspace=workspace, target=target, version=version, anchor=anchor)