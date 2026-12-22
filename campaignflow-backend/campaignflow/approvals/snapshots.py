import hashlib
import hmac
import json

from copy import deepcopy
from datetime import datetime, timezone as datetime_timezone
from uuid import UUID

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError, NotFound

from campaignflow.approvals.enums import ApprovalTargetType
from campaignflow.approvals.constants import (
    APPROVAL_CONTENT_SNAPSHOT_SCHEMA_VERSION,
    APPROVAL_CONTENT_SNAPSHOT_MAX_BYTES,
    APPROVAL_CONTENT_SNAPSHOT_HASH_ALGORITHM,
    APPROVAL_CONTENT_SNAPSHOT_HASH_LENGTH,
    APPROVAL_CONTENT_SNAPSHOT_ENCODING,
)

from campaignflow.documents.selectors import DocumentVersionSelector
from campaignflow.documents.versioning import DocumentVersionService


CONTENT_SNAPSHOT_TEXT_FIELDS = (
    "title",
    "topic",
    "description",
    "copy",
    "creative_instructions",
    "cta",
    "destination_url",
    "utm_url",
)

CONTENT_SNAPSHOT_CLIENT_VISIBLE_FIELDS = (
    "title",
    "topic",
    "copy",
    "cta",
    "destination_url",
    "hashtags",
    "publication_at",
)

CONTENT_SNAPSHOT_REFERENCE_FIELDS = (
    "platform",
    "content_format",
)

CONTENT_SNAPSHOT_REQUIRED_FIELDS = frozenset({
    "schema_version",
    "content_item_id",
    "workspace_id",
    "campaign_id",
    "client_id",
    "platform",
    "content_format",
    "hashtags",
    "publication_at",
    *CONTENT_SNAPSHOT_TEXT_FIELDS,
})

CONTENT_SNAPSHOT_REFERENCE_REQUIRED_FIELDS = frozenset({
    "id",
    "code",
    "name",
})

CONTENT_SNAPSHOT_SUPPORTED_SCHEMA_VERSIONS = frozenset({1, 2})


class ApprovalSnapshotHasher:
    @staticmethod
    def validate_payload(payload):
        if not isinstance(payload, dict) or not payload:
            raise ValidationError({
                "snapshot": "Snapshot must be a non-empty JSON object.",
            })

    @staticmethod
    def get_encoder():
        return json.JSONEncoder(
            ensure_ascii=False,
            allow_nan=False,
            sort_keys=True,
            separators=(",", ":"),
        )

    @classmethod
    def iter_encoded_chunks(cls, payload):
        cls.validate_payload(payload)

        encoder = cls.get_encoder()
        total_bytes = 0

        try:
            for chunk in encoder.iterencode(payload):
                encoded_chunk = chunk.encode(APPROVAL_CONTENT_SNAPSHOT_ENCODING)
                total_bytes += len(encoded_chunk)

                if total_bytes > APPROVAL_CONTENT_SNAPSHOT_MAX_BYTES:
                    raise ValidationError({
                        "snapshot": "Snapshot exceeds the maximum allowed payload size.",
                    })

                yield encoded_chunk

        except (TypeError, ValueError, UnicodeError, RecursionError) as exc:
            raise ValidationError({
                "snapshot": "Snapshot contains invalid JSON values.",
            }) from exc

    @classmethod
    def serialize(cls, payload):
        return b"".join(cls.iter_encoded_chunks(payload)).decode(
            APPROVAL_CONTENT_SNAPSHOT_ENCODING,
        )

    @classmethod
    def get_payload_size(cls, payload):
        return sum(
            len(chunk)
            for chunk in cls.iter_encoded_chunks(payload)
        )

    @classmethod
    def generate_hash(cls, payload):
        hasher = hashlib.new(APPROVAL_CONTENT_SNAPSHOT_HASH_ALGORITHM)

        for chunk in cls.iter_encoded_chunks(payload):
            hasher.update(chunk)

        return hasher.hexdigest()

    @staticmethod
    def validate_hash(snapshot_hash):
        if not isinstance(snapshot_hash, str):
            raise ValidationError({
                "snapshot_hash": "Snapshot hash must be a string.",
            })

        if len(snapshot_hash) != APPROVAL_CONTENT_SNAPSHOT_HASH_LENGTH:
            raise ValidationError({
                "snapshot_hash": "Invalid snapshot hash length.",
            })

        if any(character not in "0123456789abcdef" for character in snapshot_hash):
            raise ValidationError({
                "snapshot_hash": "Snapshot hash must contain lowercase hexadecimal characters.",
            })

        return snapshot_hash

    @classmethod
    def matches_hash(cls, *, payload, snapshot_hash):
        snapshot_hash = cls.validate_hash(snapshot_hash)
        calculated_hash = cls.generate_hash(payload)

        return hmac.compare_digest(calculated_hash, snapshot_hash)

    @classmethod
    def verify_integrity(cls, *, payload, snapshot_hash):
        if not cls.matches_hash(payload=payload, snapshot_hash=snapshot_hash):
            raise ValidationError({
                "snapshot": "Snapshot integrity verification failed.",
            })

        return True


class ContentApprovalSnapshotService:
    """
    Internal content snapshot operations.

    Callers must authorize access and acquire the appropriate
    workspace, campaign and content item locks before capture.
    """

    @staticmethod
    def require_atomic_transaction():
        if not transaction.get_connection().in_atomic_block:
            raise RuntimeError(
                "Content snapshot capture requires an active transaction.",
            )

    @staticmethod
    def serialize_uuid(value):
        return str(value) if value is not None else None

    @staticmethod
    def validate_uuid(value, field, nullable=False):
        if value is None and nullable:
            return None

        if not isinstance(value, str):
            raise ValidationError({
                field: "Must be a valid UUID string.",
            })

        try:
            parsed = UUID(value)
        except (ValueError, TypeError, AttributeError) as exc:
            raise ValidationError({
                field: "Must be a valid UUID string.",
            }) from exc

        if str(parsed) != value:
            raise ValidationError({
                field: "UUID must use its canonical representation.",
            })

        return value

    @staticmethod
    def serialize_datetime(value):
        if value is None:
            return None

        if not isinstance(value, datetime) or timezone.is_naive(value):
            raise ValidationError({
                "publication_at": "Datetime must include timezone information.",
            })

        return value.astimezone(
            datetime_timezone.utc,
        ).isoformat()

    @classmethod
    def validate_datetime(cls, value, field):
        if value is None:
            return None

        if not isinstance(value, str):
            raise ValidationError({
                field: "Must be a valid ISO datetime.",
            })

        try:
            parsed = datetime.fromisoformat(value)
        except ValueError as exc:
            raise ValidationError({
                field: "Must be a valid ISO datetime.",
            }) from exc

        if timezone.is_naive(parsed):
            raise ValidationError({
                field: "Datetime must include timezone information.",
            })

        if cls.serialize_datetime(parsed) != value:
            raise ValidationError({
                field: "Datetime must use the canonical UTC representation.",
            })

        return value

    @staticmethod
    def validate_hashtags(hashtags):
        if not isinstance(hashtags, list) or len(hashtags) > 100:
            raise ValidationError({
                "hashtags": "Hashtags must be a list containing at most 100 strings.",
            })

        if any(
            not isinstance(tag, str)
            or not tag.strip()
            or len(tag) > 100
            for tag in hashtags
        ):
            raise ValidationError({
                "hashtags": "Hashtags must contain valid non-empty strings.",
            })

        return hashtags

    @classmethod
    def serialize_reference(cls, instance):
        return {
            "id": cls.serialize_uuid(instance.id),
            "code": instance.code,
            "name": instance.name,
        }

    @classmethod
    def validate_reference(cls, reference, field):
        if not isinstance(reference, dict):
            raise ValidationError({
                field: "Must be a valid reference object.",
            })

        if set(reference) != CONTENT_SNAPSHOT_REFERENCE_REQUIRED_FIELDS:
            raise ValidationError({
                field: "Invalid snapshot reference fields.",
            })

        cls.validate_uuid(reference["id"], f"{field}.id")

        for key, max_length in (("code", 100), ("name", 150)):
            value = reference[key]

            if not isinstance(value, str) or not value.strip() or len(value) > max_length:
                raise ValidationError({
                    f"{field}.{key}": "Invalid reference value.",
                })

        return reference

    @staticmethod
    def validate_scope(*, workspace, content_item, include_archived=False):
        campaign = content_item.campaign

        if campaign.workspace_id != workspace.id:
            raise NotFound("Content item not found.")

        if content_item.platform.workspace_id != workspace.id:
            raise ValidationError({
                "platform": "Platform does not belong to this workspace.",
            })

        if content_item.content_format.workspace_id != workspace.id:
            raise ValidationError({
                "content_format": "Content format does not belong to this workspace.",
            })

        if campaign.client_id is not None:
            if campaign.client.workspace_id != workspace.id:
                raise ValidationError({
                    "client": "Client does not belong to this workspace.",
                })

            if not include_archived and campaign.client.is_archived:
                raise ValidationError({
                    "client": "Archived clients cannot receive new approval requests.",
                })

        if not include_archived:
            if campaign.is_archived:
                raise ValidationError({
                    "campaign": "Archived campaigns cannot receive approval requests.",
                })

            if content_item.is_archived:
                raise ValidationError({
                    "content_item": "Archived content cannot receive approval requests.",
                })

    @classmethod
    def build_snapshot(cls, *, workspace, content_item, include_archived=False):
        cls.validate_scope(
            workspace=workspace, content_item=content_item,
            include_archived=include_archived,
        )

        snapshot = {
            "schema_version": APPROVAL_CONTENT_SNAPSHOT_SCHEMA_VERSION,
            "content_item_id": cls.serialize_uuid(content_item.id),
            "workspace_id": cls.serialize_uuid(workspace.id),
            "campaign_id": cls.serialize_uuid(content_item.campaign_id),
            "client_id": cls.serialize_uuid(content_item.campaign.client_id),
            "platform": cls.serialize_reference(content_item.platform),
            "content_format": cls.serialize_reference(content_item.content_format),
            "hashtags": deepcopy(content_item.hashtags),
            "publication_at": cls.serialize_datetime(content_item.publication_at),
        }

        for field in CONTENT_SNAPSHOT_TEXT_FIELDS:
            snapshot[field] = getattr(content_item, field)

        # No-media requests deliberately retain v1 to preserve existing hashes.
        # Media is immutable, ordered and bound to the exact content revision.
        from campaignflow.media.snapshots import content_media_snapshot
        media = content_media_snapshot(workspace=workspace, content_item=content_item)
        if media:
            snapshot["schema_version"] = 2
            snapshot["media"] = media
        else:
            snapshot["schema_version"] = 1

        cls.validate_snapshot(snapshot)

        return snapshot

    @classmethod
    def validate_snapshot(cls, snapshot):
        ApprovalSnapshotHasher.validate_payload(snapshot)

        schema_version = snapshot.get("schema_version")

        if type(schema_version) is not int or schema_version not in CONTENT_SNAPSHOT_SUPPORTED_SCHEMA_VERSIONS:
            raise ValidationError({
                "schema_version": "Unsupported content snapshot schema version.",
            })

        required_fields = CONTENT_SNAPSHOT_REQUIRED_FIELDS | ({"media"} if schema_version == 2 else set())
        missing_fields = required_fields - set(snapshot)
        unknown_fields = set(snapshot) - required_fields

        if missing_fields or unknown_fields:
            raise ValidationError({
                "snapshot": {
                    "missing_fields": sorted(missing_fields),
                    "unknown_fields": sorted(unknown_fields),
                },
            })

        for field in ("content_item_id", "workspace_id", "campaign_id"):
            cls.validate_uuid(snapshot[field], field)

        cls.validate_uuid(snapshot["client_id"], "client_id", nullable=True)

        for field in CONTENT_SNAPSHOT_REFERENCE_FIELDS:
            cls.validate_reference(snapshot[field], field)

        for field in CONTENT_SNAPSHOT_TEXT_FIELDS:
            if not isinstance(snapshot[field], str):
                raise ValidationError({
                    field: "Must be a string.",
                })

        if not snapshot["title"].strip():
            raise ValidationError({
                "title": "Content title cannot be empty.",
            })

        for field in ("title", "topic", "cta"):
            if len(snapshot[field]) > 255:
                raise ValidationError({
                    field: "Cannot exceed 255 characters.",
                })

        for field in ("destination_url", "utm_url"):
            if len(snapshot[field]) > 2048:
                raise ValidationError({
                    field: "Cannot exceed 2048 characters.",
                })

        cls.validate_hashtags(snapshot["hashtags"])
        cls.validate_datetime(snapshot["publication_at"], "publication_at")
        if schema_version == 2:
            from campaignflow.media.snapshots import validate_media_snapshot
            validate_media_snapshot(snapshot["media"])

        return snapshot

    @classmethod
    def capture(cls, *, workspace, content_item):
        cls.require_atomic_transaction()

        snapshot = cls.build_snapshot(
            workspace=workspace, content_item=content_item,
        )

        snapshot_hash = ApprovalSnapshotHasher.generate_hash(snapshot)

        return {
            "content_snapshot": snapshot,
            "content_snapshot_hash": snapshot_hash,
            "content_snapshot_schema_version": snapshot["schema_version"],
            "content_revision": content_item.approval_revision,
        }

    @classmethod
    def validate_request_snapshot(cls, *, approval_request):
        if approval_request.target_type != ApprovalTargetType.CONTENT:
            raise ValidationError({
                "target_type": "Approval request is not a content approval.",
            })

        if approval_request.content_item_id is None:
            raise ValidationError({
                "content_item": "Content approval target is missing.",
            })

        snapshot = approval_request.content_snapshot

        cls.validate_snapshot(snapshot)

        if snapshot["schema_version"] != approval_request.content_snapshot_schema_version:
            raise ValidationError({
                "snapshot": "Snapshot schema version mismatch.",
            })

        expected_scope = {
            "content_item_id": cls.serialize_uuid(approval_request.content_item_id),
            "workspace_id": cls.serialize_uuid(approval_request.workspace_id),
            "campaign_id": cls.serialize_uuid(approval_request.campaign_id),
            "client_id": cls.serialize_uuid(approval_request.client_id),
        }

        for field, expected_value in expected_scope.items():
            if snapshot[field] != expected_value:
                raise ValidationError({
                    "snapshot": f"Snapshot scope mismatch: {field}.",
                })

        ApprovalSnapshotHasher.verify_integrity(
            payload=snapshot,
            snapshot_hash=approval_request.content_snapshot_hash,
        )

        return snapshot

    @classmethod
    def get_internal_snapshot(cls, *, approval_request):
        snapshot = cls.validate_request_snapshot(
            approval_request=approval_request,
        )

        return deepcopy(snapshot)

    @classmethod
    def get_client_snapshot(cls, *, approval_request):
        snapshot = cls.validate_request_snapshot(
            approval_request=approval_request,
        )

        projection = {
            "schema_version": snapshot["schema_version"],
            "content_item_id": snapshot["content_item_id"],
            "platform": {
                "code": snapshot["platform"]["code"],
                "name": snapshot["platform"]["name"],
            },
            "content_format": {
                "code": snapshot["content_format"]["code"],
                "name": snapshot["content_format"]["name"],
            },
        }

        for field in CONTENT_SNAPSHOT_CLIENT_VISIBLE_FIELDS:
            projection[field] = deepcopy(snapshot[field])

        if snapshot["schema_version"] == 2:
            projection["media"] = deepcopy(snapshot["media"])

        return projection

    @classmethod
    def get_current_hash(cls, *, workspace, content_item):
        snapshot = cls.build_snapshot(
            workspace=workspace,
            content_item=content_item,
            include_archived=True,
        )

        return ApprovalSnapshotHasher.generate_hash(snapshot)

    @classmethod
    def is_stale(cls, *, workspace, approval_request, content_item):
        if approval_request.workspace_id != workspace.id:
            raise NotFound("Approval request not found.")

        cls.validate_request_snapshot(
            approval_request=approval_request,
        )

        if approval_request.content_item_id != content_item.id:
            raise ValidationError({
                "content_item": "Content item does not match the approval target.",
            })

        cls.validate_scope(
            workspace=workspace, content_item=content_item,
            include_archived=True,
        )

        if content_item.is_archived or content_item.campaign.is_archived:
            return True

        if content_item.campaign_id != approval_request.campaign_id:
            return True

        if content_item.campaign.client_id != approval_request.client_id:
            return True

        if content_item.campaign.client_id is not None and content_item.campaign.client.is_archived:
            return True

        # No guessing/backfilling of historical revisions. Legacy approvals
        # remain readable but cannot authorize a current content revision.
        if (
            approval_request.content_revision is None
            or approval_request.content_revision != content_item.approval_revision
        ):
            return True

        current_hash = cls.get_current_hash(
            workspace=workspace, content_item=content_item,
        )

        return not hmac.compare_digest(
            current_hash, approval_request.content_snapshot_hash,
        )

    @classmethod
    def require_current_snapshot(cls, *, workspace, approval_request, content_item):
        cls.require_atomic_transaction()

        if cls.is_stale(
            workspace=workspace,
            approval_request=approval_request,
            content_item=content_item,
        ):
            raise ValidationError({
                "approval_request": "Content has changed since submission. A new approval request is required.",
                "code": "stale_content_snapshot",
            })

    @classmethod
    def get_changed_fields(cls, *, workspace, approval_request, content_item):
        if approval_request.workspace_id != workspace.id:
            raise NotFound("Approval request not found.")

        if approval_request.content_item_id != content_item.id:
            raise ValidationError({
                "content_item": "Content item does not match the approval target.",
            })

        previous = cls.validate_request_snapshot(
            approval_request=approval_request,
        )

        current = cls.build_snapshot(
            workspace=workspace,
            content_item=content_item,
            include_archived=True,
        )

        return [
            field
            for field in sorted(set(previous) | set(current))
            if previous.get(field) != current.get(field)
        ]


class DocumentApprovalSnapshotService:
    """
    Internal integration with immutable DocumentVersion history.

    Callers must authorize the user and lock the document before
    capturing or validating the current approval target.
    """

    @staticmethod
    def require_atomic_transaction():
        if not transaction.get_connection().in_atomic_block:
            raise RuntimeError(
                "Document approval capture requires an active transaction.",
            )

    @staticmethod
    def validate_scope(*, workspace, document, include_archived=False):
        campaign = document.campaign

        if campaign.workspace_id != workspace.id:
            raise NotFound("Document not found.")

        if campaign.client_id is not None:
            if campaign.client.workspace_id != workspace.id:
                raise ValidationError({
                    "client": "Client does not belong to this workspace.",
                })

            if not include_archived and campaign.client.is_archived:
                raise ValidationError({
                    "client": "Archived clients cannot receive approval requests.",
                })

        if not include_archived:
            if campaign.is_archived:
                raise ValidationError({
                    "campaign": "Archived campaigns cannot receive approval requests.",
                })

            if document.is_archived:
                raise ValidationError({
                    "document": "Archived documents cannot receive approval requests.",
                })

    @classmethod
    def get_version(cls, *, workspace, document, version_id, include_archived_campaign=False):
        cls.validate_scope(
            workspace=workspace, document=document,
            include_archived=True,
        )

        version = DocumentVersionSelector.get_version(
            workspace=workspace,
            document_id=document.id,
            version_id=version_id,
            include_archived_campaign=include_archived_campaign,
        )

        if version is None or version.document_id != document.id:
            raise NotFound("Document version not found.")

        DocumentVersionService.check_schema(version)

        return version

    @classmethod
    def get_current_version(cls, *, workspace, document):
        cls.validate_scope(
            workspace=workspace, document=document,
        )

        version = DocumentVersionService.check_head(
            workspace=workspace, document=document,
        )

        if version is None:
            raise ValidationError({
                "document_version": "Document version history must be initialized before submission.",
            })

        DocumentVersionService.check_schema(version)

        return version

    @classmethod
    def validate_submission_version(cls, *, workspace, document, version_id=None):
        cls.require_atomic_transaction()

        current_version = cls.get_current_version(
            workspace=workspace, document=document,
        )

        if version_id is not None:
            requested_version = cls.get_version(
                workspace=workspace, document=document,
                version_id=version_id,
            )

            if requested_version.id != current_version.id:
                raise ValidationError({
                    "document_version_id": "Only the latest document version can be submitted for approval.",
                })

        if current_version.document_revision != document.revision:
            raise ValidationError({
                "document_version": "Document revision and version history are not synchronized.",
            })

        return current_version

    @classmethod
    def capture(cls, *, workspace, document, version_id=None):
        cls.require_atomic_transaction()

        version = cls.validate_submission_version(
            workspace=workspace,
            document=document,
            version_id=version_id,
        )

        return {
            "document": document,
            "document_version": version,
            "content_snapshot": None,
            "content_snapshot_hash": "",
            "content_snapshot_schema_version": None,
            "content_revision": None,
        }

    @classmethod
    def validate_request_version(cls, *, workspace, approval_request):
        if approval_request.workspace_id != workspace.id:
            raise NotFound("Approval request not found.")

        if approval_request.target_type != ApprovalTargetType.DOCUMENT:
            raise ValidationError({
                "target_type": "Approval request is not a document approval.",
            })

        if approval_request.document_id is None or approval_request.document_version_id is None:
            raise ValidationError({
                "document_version": "Document approval version is missing.",
            })

        document = approval_request.document

        cls.validate_scope(
            workspace=workspace, document=document,
            include_archived=True,
        )

        if (
            document.campaign_id != approval_request.campaign_id
            or document.campaign.client_id != approval_request.client_id
        ):
            raise ValidationError({"document": "Document approval scope does not match the submitted target."})

        version = cls.get_version(
            workspace=workspace,
            document=document,
            version_id=approval_request.document_version_id,
            include_archived_campaign=True,
        )

        if version.document_id != approval_request.document_id:
            raise ValidationError({
                "document_version": "Document version does not match the approval target.",
            })

        return version

    @classmethod
    def get_internal_snapshot(cls, *, workspace, approval_request):
        version = cls.validate_request_version(
            workspace=workspace,
            approval_request=approval_request,
        )

        return DocumentVersionService.reconstruct(
            workspace=workspace,
            document_id=approval_request.document_id,
            version_id=version.id,
            include_archived_campaign=True,
        )

    @classmethod
    def get_version_summary(cls, *, workspace, approval_request):
        version = cls.validate_request_version(
            workspace=workspace,
            approval_request=approval_request,
        )

        return {
            "document_id": str(approval_request.document_id),
            "document_version_id": str(version.id),
            "version_number": version.version_number,
            "document_revision": version.document_revision,
            "schema_version": version.schema_version,
            "created_at": version.created_at,
        }

    @classmethod
    def get_client_snapshot(cls, *, workspace, approval_request):
        """
        Fail closed until document-level client visibility
        and historical content projection are implemented.
        """

        cls.validate_request_version(
            workspace=workspace,
            approval_request=approval_request,
        )

        raise ValidationError({
            "document": "Client-visible document projection is not configured.",
            "code": "document_client_projection_unavailable",
        })

    @classmethod
    def is_stale(cls, *, workspace, approval_request, document):
        version = cls.validate_request_version(
            workspace=workspace,
            approval_request=approval_request,
        )

        if document.id != approval_request.document_id:
            raise ValidationError({
                "document": "Document does not match the approval target.",
            })

        cls.validate_scope(
            workspace=workspace, document=document,
            include_archived=True,
        )

        if document.is_archived or document.campaign.is_archived:
            return True

        if document.campaign_id != approval_request.campaign_id:
            return True

        if document.campaign.client_id != approval_request.client_id:
            return True

        if document.campaign.client_id is not None and document.campaign.client.is_archived:
            return True

        return not DocumentVersionService.is_approval_version_current(
            workspace=workspace,
            document=document,
            version_id=version.id,
        )

    @classmethod
    def require_current_version(cls, *, workspace, approval_request, document):
        cls.require_atomic_transaction()

        if cls.is_stale(
            workspace=workspace,
            approval_request=approval_request,
            document=document,
        ):
            raise ValidationError({
                "approval_request": "Document has changed since submission. A new approval request is required.",
                "code": "stale_document_version",
            })


class ApprovalSnapshotService:
    """
    Unified snapshot interface for approval request services.
    """

    @classmethod
    def capture(cls, *, workspace, target_type, content_item=None, document=None, document_version_id=None):
        if target_type == ApprovalTargetType.CONTENT:
            if content_item is None or document is not None or document_version_id is not None:
                raise ValidationError({
                    "target_type": "Content approval requires exactly one content item.",
                })

            snapshot_data = ContentApprovalSnapshotService.capture(
                workspace=workspace,
                content_item=content_item,
            )

            return {
                "content_item": content_item,
                "document": None,
                "document_version": None,
                **snapshot_data,
            }

        if target_type == ApprovalTargetType.DOCUMENT:
            if document is None or content_item is not None:
                raise ValidationError({
                    "target_type": "Document approval requires exactly one document.",
                })

            snapshot_data = DocumentApprovalSnapshotService.capture(
                workspace=workspace,
                document=document,
                version_id=document_version_id,
            )

            return {
                "content_item": None,
                **snapshot_data,
            }

        raise ValidationError({
            "target_type": "Unsupported approval target type.",
        })

    @classmethod
    def validate_integrity(cls, *, workspace, approval_request):
        if approval_request.workspace_id != workspace.id:
            raise NotFound("Approval request not found.")

        if approval_request.target_type == ApprovalTargetType.CONTENT:
            ContentApprovalSnapshotService.validate_request_snapshot(
                approval_request=approval_request,
            )

            return True

        if approval_request.target_type == ApprovalTargetType.DOCUMENT:
            DocumentApprovalSnapshotService.validate_request_version(
                workspace=workspace,
                approval_request=approval_request,
            )

            return True

        raise ValidationError({
            "target_type": "Unsupported approval target type.",
        })

    @classmethod
    def is_stale(cls, *, workspace, approval_request, content_item=None, document=None):
        if approval_request.workspace_id != workspace.id:
            raise NotFound("Approval request not found.")

        if approval_request.target_type == ApprovalTargetType.CONTENT:
            if content_item is None or document is not None:
                raise ValidationError({
                    "content_item": "Current content item is required.",
                })

            return ContentApprovalSnapshotService.is_stale(
                workspace=workspace,
                approval_request=approval_request,
                content_item=content_item,
            )

        if approval_request.target_type == ApprovalTargetType.DOCUMENT:
            if document is None or content_item is not None:
                raise ValidationError({
                    "document": "Current document is required.",
                })

            return DocumentApprovalSnapshotService.is_stale(
                workspace=workspace,
                approval_request=approval_request,
                document=document,
            )

        raise ValidationError({
            "target_type": "Unsupported approval target type.",
        })

    @classmethod
    def require_current_target(cls, *, workspace, approval_request, content_item=None, document=None):
        if not transaction.get_connection().in_atomic_block:
            raise RuntimeError(
                "Approval target validation requires an active transaction.",
            )

        if cls.is_stale(
            workspace=workspace,
            approval_request=approval_request,
            content_item=content_item,
            document=document,
        ):
            raise ValidationError({
                "approval_request": "The approval target has changed. A new approval request is required.",
                "code": "stale_approval_target",
            })

    @classmethod
    def get_internal_snapshot(cls, *, workspace, approval_request):
        if approval_request.workspace_id != workspace.id:
            raise NotFound("Approval request not found.")

        if approval_request.target_type == ApprovalTargetType.CONTENT:
            return ContentApprovalSnapshotService.get_internal_snapshot(
                approval_request=approval_request,
            )

        if approval_request.target_type == ApprovalTargetType.DOCUMENT:
            return DocumentApprovalSnapshotService.get_internal_snapshot(
                workspace=workspace,
                approval_request=approval_request,
            )

        raise ValidationError({
            "target_type": "Unsupported approval target type.",
        })

    @classmethod
    def get_client_snapshot(cls, *, workspace, approval_request):
        if approval_request.workspace_id != workspace.id:
            raise NotFound("Approval request not found.")

        if approval_request.target_type == ApprovalTargetType.CONTENT:
            return ContentApprovalSnapshotService.get_client_snapshot(
                approval_request=approval_request,
            )

        if approval_request.target_type == ApprovalTargetType.DOCUMENT:
            return DocumentApprovalSnapshotService.get_client_snapshot(
                workspace=workspace,
                approval_request=approval_request,
            )

        raise ValidationError({
            "target_type": "Unsupported approval target type.",
        })
