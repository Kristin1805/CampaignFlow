from copy import deepcopy
from datetime import datetime, timezone

from django.core.exceptions import ValidationError
from django.db import transaction

from campaignflow.documents import constants as C
from campaignflow.documents.enums import DocumentVersionStorageType
from campaignflow.documents.exceptions import DocumentVersionIntegrityError, DocumentVersionSnapshotError
from campaignflow.documents.models import DocumentVersionSnapshot, DocumentVersionSnapshotTable, DocumentVersionSnapshotRow
from campaignflow.documents.selectors import DocumentVersionSelector
from campaignflow.documents.validators import DocumentVersionValidator


def _iso(value):
    return value.astimezone(timezone.utc).isoformat() if isinstance(value, datetime) else value.isoformat() if value is not None else None


class DocumentSnapshotService:
    """Internal snapshot operations. Caller authorizes access and locks the live document before capture/write."""

    @staticmethod
    def get_metadata(*, document):
        metadata = {}
        for field in C.DOCUMENT_VERSION_METADATA_FIELDS:
            value = getattr(document, field)
            if field in C.DOCUMENT_VERSION_METADATA_REFERENCE_FIELDS:
                value = str(value) if value is not None else None
            elif field in C.DOCUMENT_VERSION_METADATA_DATE_FIELDS | C.DOCUMENT_VERSION_METADATA_DATETIME_FIELDS:
                value = _iso(value)
            metadata[field] = value
        return metadata

    @staticmethod
    def serialize_table(table):
        return {'id': str(table.id), 'section_id': table.section_id, 'columns': deepcopy(table.columns), 'settings': deepcopy(table.settings), 'schema_revision': table.schema_revision, 'created_at': _iso(table.created_at), 'updated_at': _iso(table.updated_at), 'rows': {}}

    @staticmethod
    def serialize_row(row):
        return {'id': str(row.id), 'position': row.position, 'values': deepcopy(row.values), 'revision': row.revision, 'created_at': _iso(row.created_at), 'updated_at': _iso(row.updated_at)}

    @staticmethod
    def validate_scope(*, workspace, document):
        campaign = document.campaign
        if (
            document.workspace_id != workspace.id
            or campaign.is_archived
            or (
                campaign.client_id is not None
                and (campaign.client.workspace_id != workspace.id or campaign.client.is_archived)
            )
        ):
            raise DocumentVersionIntegrityError(document_id=document.id)

    @classmethod
    def capture(cls, *, workspace, document):
        cls.validate_scope(workspace=workspace, document=document)
        if not transaction.get_connection().in_atomic_block:
            raise RuntimeError('Snapshot capture requires a transaction and a locked document.')
        tables = {str(table.id): cls.serialize_table(table) for table in DocumentVersionSelector.get_live_snapshot_tables(workspace=workspace, document_id=document.id)}
        total_rows = 0
        for row in DocumentVersionSelector.iter_live_snapshot_rows(workspace=workspace, document_id=document.id):
            table = tables.get(str(row.table_id))
            total_rows += 1
            if table is None or total_rows > C.MAX_DOCUMENT_VERSION_TOTAL_ROWS or len(table['rows']) >= C.MAX_DOCUMENT_VERSION_TABLE_ROWS:
                raise DocumentVersionSnapshotError(document_id=document.id)
            table['rows'][str(row.id)] = cls.serialize_row(row)
        state = {'schema_version': C.DOCUMENT_HISTORY_SCHEMA_VERSION, 'metadata': cls.get_metadata(document=document), 'structure': deepcopy(document.structure_snapshot), 'content': deepcopy(document.content), 'tables': tables}
        cls.validate_state(state, document_id=document.id)
        return state

    @staticmethod
    def validate_state(state, *, document_id=None, version_id=None):
        try:
            return DocumentVersionValidator.validate_state(state)
        except ValidationError as exc:
            raise DocumentVersionSnapshotError(document_id=document_id, version_id=version_id) from exc

    @staticmethod
    def get_payload_size(state):
        # Exact compact JSON byte count without serializing the entire state into one string.
        import json
        encoder = json.JSONEncoder(ensure_ascii=False, allow_nan=False, separators=(',', ':'))
        return sum(len(chunk.encode('utf-8')) for chunk in encoder.iterencode(state))

    @classmethod
    @transaction.atomic
    def create(cls, *, workspace, document, version, state):
        cls.validate_scope(workspace=workspace, document=document)
        if version.document_id != document.id or version.storage_type != DocumentVersionStorageType.SNAPSHOT or version.schema_version != state.get('schema_version'):
            raise DocumentVersionIntegrityError(document_id=document.id, version_id=version.id)
        cls.validate_state(state, document_id=document.id, version_id=version.id)
        tables = state['tables']
        snapshot = DocumentVersionSnapshot.objects.create(version=version, metadata=state['metadata'], structure=state['structure'], content=state['content'], table_count=len(tables), row_count=sum(len(table['rows']) for table in tables.values()), payload_size=cls.get_payload_size(state))
        snapshot_tables = [DocumentVersionSnapshotTable(snapshot=snapshot, table_id=table['id'], section_id=table['section_id'], columns=table['columns'], settings=table['settings'], schema_revision=table['schema_revision'], row_count=len(table['rows']), original_created_at=table['created_at'], original_updated_at=table['updated_at']) for table in tables.values()]
        DocumentVersionSnapshotTable.objects.bulk_create(snapshot_tables, batch_size=C.DOCUMENT_VERSION_SNAPSHOT_ROW_BATCH_SIZE)
        batch = []
        for snapshot_table in snapshot_tables:
            for row in tables[str(snapshot_table.table_id)]['rows'].values():
                batch.append(DocumentVersionSnapshotRow(snapshot_table=snapshot_table, row_id=row['id'], position=row['position'], values=row['values'], revision=row['revision'], original_created_at=row['created_at'], original_updated_at=row['updated_at']))
                if len(batch) >= C.DOCUMENT_VERSION_SNAPSHOT_ROW_BATCH_SIZE:
                    DocumentVersionSnapshotRow.objects.bulk_create(batch, batch_size=C.DOCUMENT_VERSION_SNAPSHOT_ROW_BATCH_SIZE)
                    batch.clear()
        if batch:
            DocumentVersionSnapshotRow.objects.bulk_create(batch, batch_size=C.DOCUMENT_VERSION_SNAPSHOT_ROW_BATCH_SIZE)
        return snapshot

    @classmethod
    def load(cls, *, workspace, document_id, version_id, include_archived_campaign=False):
        # The caller must authorize historical approval access before opting in.
        scope = dict(
            workspace=workspace, document_id=document_id, version_id=version_id,
            include_archived_campaign=include_archived_campaign,
        )
        version = DocumentVersionSelector.get_version(**scope)
        snapshot = DocumentVersionSelector.get_snapshot(**scope)
        if snapshot is None or version.storage_type != DocumentVersionStorageType.SNAPSHOT:
            raise DocumentVersionSnapshotError(document_id=document_id, version_id=version_id)
        tables, by_pk, expected_counts = {}, {}, {}
        for table in DocumentVersionSelector.get_snapshot_tables(**scope):
            table_id = str(table.table_id)
            if table_id in tables or len(tables) >= C.MAX_DOCUMENT_VERSION_TABLES:
                raise DocumentVersionIntegrityError(document_id=document_id, version_id=version_id)
            tables[table_id] = {'id': table_id, 'section_id': table.section_id, 'columns': table.columns, 'settings': table.settings, 'schema_revision': table.schema_revision, 'created_at': _iso(table.original_created_at), 'updated_at': _iso(table.original_updated_at), 'rows': {}}
            by_pk[table.id] = tables[table_id]
            expected_counts[table_id] = table.row_count
        total_rows = 0
        for row in DocumentVersionSelector.iter_snapshot_rows(**scope):
            table = by_pk.get(row.snapshot_table_id)
            row_id = str(row.row_id)
            total_rows += 1
            if table is None or row_id in table['rows'] or total_rows > C.MAX_DOCUMENT_VERSION_TOTAL_ROWS or len(table['rows']) >= C.MAX_DOCUMENT_VERSION_TABLE_ROWS:
                raise DocumentVersionIntegrityError(document_id=document_id, version_id=version_id)
            table['rows'][row_id] = {'id': row_id, 'position': row.position, 'values': row.values, 'revision': row.revision, 'created_at': _iso(row.original_created_at), 'updated_at': _iso(row.original_updated_at)}
        if len(tables) != snapshot.table_count or total_rows != snapshot.row_count or any(len(table['rows']) != expected_counts[key] for key, table in tables.items()):
            raise DocumentVersionIntegrityError(document_id=document_id, version_id=version_id)
        state = {'schema_version': version.schema_version, 'metadata': snapshot.metadata, 'structure': snapshot.structure, 'content': snapshot.content, 'tables': tables}
        cls.validate_state(state, document_id=document_id, version_id=version_id)
        return state