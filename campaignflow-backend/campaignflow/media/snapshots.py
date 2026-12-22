"""Approval schema v2 media portion, no mutable asset metadata in the hash."""
from uuid import UUID

from rest_framework.exceptions import ValidationError

from .constants import MAX_CONTENT_MEDIA
from .enums import MediaKind
from .selectors import MediaSelector


def content_media_snapshot(*, workspace, content_item):
    collection = MediaSelector.content_collection(workspace.pk, content_item.pk, content_item.approval_revision)
    payload = []
    for entry in MediaSelector.entries(collection):
        version = entry.version
        blob = version.blob
        if version.asset.workspace_id != workspace.pk or blob.workspace_id != workspace.pk:
            raise ValidationError({"media": "Media scope mismatch."})
        if version.asset.campaign_id is not None and (
            version.asset.campaign_id != content_item.campaign_id
            or version.asset.client_id != content_item.campaign.client_id
        ):
            raise ValidationError({"media": "Media campaign scope mismatch."})
        payload.append({
            "version_id": str(version.pk), "sha256": blob.sha256,
            "position": entry.position, "kind": blob.kind,
            "mime_type": blob.mime_type, "size": blob.size,
        })
    return payload


def validate_media_snapshot(payload):
    if not isinstance(payload, list) or len(payload) > MAX_CONTENT_MEDIA:
        raise ValidationError({"media": "Invalid media list."})
    seen = set()
    previous = 0
    for entry in payload:
        if not isinstance(entry, dict) or set(entry) != {"version_id", "sha256", "position", "kind", "mime_type", "size"}:
            raise ValidationError({"media": "Invalid media entry."})
        try:
            if str(UUID(entry["version_id"])) != entry["version_id"]:
                raise ValueError
        except (TypeError, ValueError, AttributeError):
            raise ValidationError({"media": "Invalid version ID."}) from None
        pos = entry["position"]
        digest = entry["sha256"]
        if (type(pos) is not int or not previous < pos <= MAX_CONTENT_MEDIA
                or entry["version_id"] in seen or not isinstance(digest, str)
                or len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest)
                or entry["kind"] not in MediaKind.values
                or not isinstance(entry["mime_type"], str) or not entry["mime_type"]
                or type(entry["size"]) is not int or entry["size"] < 1):
            raise ValidationError({"media": "Invalid or duplicate media entry."})
        previous = pos
        seen.add(entry["version_id"])
    return payload
