"""Called only by DocumentVersionService under the existing target lock."""
from django.db import transaction
from django.core.exceptions import ValidationError

from .models import MediaCollection, MediaCollectionEntry
from .selectors import MediaSelector


def record_document_media(*, workspace, document, version, previous_version,
                          restored_from=None, media_entries=None, user=None):
    if not transaction.get_connection().in_atomic_block:
        raise RuntimeError("Document media history requires an atomic transaction.")
    if document.campaign.workspace_id != workspace.pk or version.document_id != document.pk:
        raise ValidationError("Invalid document media scope.")
    if previous_version is not None and previous_version.document_revision == version.document_revision:
        # Non-material checkpoints share the same exact attachment set.
        if media_entries is not None or (
            restored_from is not None and restored_from.document_revision != version.document_revision
        ):
            raise ValidationError("Media changes require a new material document revision.")
        return
    source = restored_from if restored_from is not None else previous_version
    source_collection = MediaSelector.document_collection(
        workspace.pk, document.pk, source.document_revision,
    ) if source is not None else None
    if media_entries is None and source_collection is None:
        return
    pairs = media_entries if media_entries is not None else [
        (entry.position, entry.version) for entry in MediaSelector.entries(source_collection)
    ]
    for _, media_version in pairs:
        asset = media_version.asset
        if asset.workspace_id != workspace.pk or media_version.blob.workspace_id != workspace.pk or (
            asset.campaign_id is not None and (
                asset.campaign_id != document.campaign_id or asset.client_id != document.campaign.client_id
            )
        ):
            raise ValidationError("Invalid document media scope.")
    collection = MediaCollection.objects.create(
        document=document, document_version=version, target_revision=version.document_revision,
        created_by=user or document.updated_by or document.created_by,
    )
    MediaCollectionEntry.objects.bulk_create([
        MediaCollectionEntry(collection=collection, version=media_version, position=position)
        for position, media_version in pairs
    ])
