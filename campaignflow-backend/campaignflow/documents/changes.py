from copy import deepcopy

from django.core.exceptions import ValidationError

from campaignflow.documents import constants as C
from campaignflow.documents.enums import DocumentVersionChangeType as ChangeType, DocumentVersionEntityType as EntityType
from campaignflow.documents.exceptions import DocumentVersionIntegrityError, DocumentVersionLimitExceeded
from campaignflow.documents.validators import DocumentVersionValidator, validate_json_size


_MISSING = object()


def _equal(left, right):
    if left is _MISSING or right is _MISSING:
        return left is right
    if type(left) is not type(right):
        return False
    if isinstance(left, dict):
        return left.keys() == right.keys() and all(_equal(left[key], right[key]) for key in left)
    if isinstance(left, list):
        return len(left) == len(right) and all(_equal(a, b) for a, b in zip(left, right))
    return left == right


class DocumentChangeBuilder:
    """Build ordered JSON changes without database access."""

    def __init__(self, *, document_id):
        self.document_id = str(document_id)
        self.changes = []
        self.payload_size = 2

    def add(self, *, path, entity_type, entity_id, previous=_MISSING, new=_MISSING, parent_entity_id='', section_id='', table_id=None, row_id=None, column_id='', field_name='', reorder=False):
        if _equal(previous, new):
            return
        previous_exists, new_exists = previous is not _MISSING, new is not _MISSING
        operation = ChangeType.CREATE if not previous_exists else ChangeType.DELETE if not new_exists else ChangeType.REORDER if reorder else ChangeType.UPDATE
        change = {
            'sequence': len(self.changes) + 1, 'entity_type': str(entity_type), 'operation_type': str(operation),
            'entity_id': str(entity_id), 'parent_entity_id': str(parent_entity_id), 'section_id': section_id,
            'table_id': str(table_id) if table_id is not None else None, 'row_id': str(row_id) if row_id is not None else None,
            'column_id': column_id, 'field_name': field_name, 'path': list(path),
            'previous_exists': previous_exists, 'new_exists': new_exists,
            'previous_value': deepcopy(previous) if previous_exists else None, 'new_value': deepcopy(new) if new_exists else None,
        }
        if len(self.changes) >= C.MAX_DOCUMENT_VERSION_DELTA_CHANGES:
            raise DocumentVersionLimitExceeded(limit=C.MAX_DOCUMENT_VERSION_DELTA_CHANGES, actual=len(self.changes) + 1, resource='delta_changes')
        for field in ('previous_value', 'new_value'):
            try:
                validate_json_size(change[field], C.MAX_DOCUMENT_VERSION_CHANGE_VALUE_BYTES, field)
            except ValidationError as exc:
                # Invalid JSON must still fail snapshot validation; callers may try a snapshot.
                raise DocumentVersionLimitExceeded(limit=C.MAX_DOCUMENT_VERSION_CHANGE_VALUE_BYTES, resource=field) from exc
        DocumentVersionValidator.validate_change(change)
        try:
            size = validate_json_size(change, C.MAX_DOCUMENT_VERSION_DELTA_BYTES, 'change')
        except ValidationError as exc:
            raise DocumentVersionLimitExceeded(limit=C.MAX_DOCUMENT_VERSION_DELTA_BYTES, resource='delta_bytes') from exc
        total = self.payload_size + size + bool(self.changes)
        if total > C.MAX_DOCUMENT_VERSION_DELTA_BYTES:
            raise DocumentVersionLimitExceeded(limit=C.MAX_DOCUMENT_VERSION_DELTA_BYTES, actual=total, resource='delta_bytes')
        self.changes.append(change)
        self.payload_size = total

    def add_row(self, *, table_id, section_id, row_id, previous=_MISSING, new=_MISSING):
        table_id, row_id = str(table_id), str(row_id)
        path = ['tables', table_id, 'rows', row_id]
        identity = dict(entity_type=EntityType.ROW, entity_id=row_id, parent_entity_id=table_id, section_id=section_id, table_id=table_id, row_id=row_id)
        if previous is _MISSING or new is _MISSING:
            self.add(path=path, previous=previous, new=new, **identity)
            return
        for field in sorted(previous.keys() | new.keys()):
            if field == 'values':
                before, after = previous[field], new[field]
                for column_id in sorted(before.keys() | after.keys()):
                    self.add(path=path + ['values', column_id], entity_type=EntityType.CELL, entity_id=row_id, parent_entity_id=table_id, section_id=section_id, table_id=table_id, row_id=row_id, column_id=column_id, previous=before.get(column_id, _MISSING), new=after.get(column_id, _MISSING))
            else:
                self.add(path=path + [field], previous=previous.get(field, _MISSING), new=new.get(field, _MISSING), field_name=field, reorder=field == 'position', **identity)

    def add_table(self, *, table_id, previous=_MISSING, new=_MISSING):
        table_id = str(table_id)
        table = new if new is not _MISSING else previous
        if table is _MISSING:
            return
        section_id = table['section_id']
        path = ['tables', table_id]
        identity = dict(entity_type=EntityType.TABLE, entity_id=table_id, parent_entity_id=self.document_id, section_id=section_id, table_id=table_id)
        if previous is _MISSING or new is _MISSING:
            self.add(path=path, previous=previous, new=new, **identity)
            return
        for field in sorted(previous.keys() | new.keys()):
            if field == 'rows':
                before, after = previous[field], new[field]
                for row_id in sorted(before.keys() | after.keys()):
                    self.add_row(table_id=table_id, section_id=section_id, row_id=row_id, previous=before.get(row_id, _MISSING), new=after.get(row_id, _MISSING))
            else:
                self.add(path=path + [field], previous=previous.get(field, _MISSING), new=new.get(field, _MISSING), field_name=field, **identity)

    def build(self):
        return deepcopy(self.changes)


class DocumentChangeEngine:
    @staticmethod
    def diff(*, document_id, previous, new):
        if previous['schema_version'] != new['schema_version']:
            raise DocumentVersionIntegrityError(document_id=document_id)
        builder = DocumentChangeBuilder(document_id=document_id)
        for field in C.DOCUMENT_VERSION_METADATA_FIELDS:
            builder.add(path=['metadata', field], entity_type=EntityType.METADATA, entity_id=document_id, field_name=field, previous=previous['metadata'][field], new=new['metadata'][field])
        builder.add(path=['structure'], entity_type=EntityType.STRUCTURE, entity_id=document_id, previous=previous['structure'], new=new['structure'])
        before, after = previous['content']['sections'], new['content']['sections']
        for section_id in sorted(before.keys() | after.keys()):
            builder.add(path=['content', 'sections', section_id], entity_type=EntityType.SECTION, entity_id=section_id, parent_entity_id=document_id, section_id=section_id, previous=before.get(section_id, _MISSING), new=after.get(section_id, _MISSING))
        before, after = previous['tables'], new['tables']
        for table_id in sorted(before.keys() | after.keys()):
            builder.add_table(table_id=table_id, previous=before.get(table_id, _MISSING), new=after.get(table_id, _MISSING))
        return builder.build()

    @staticmethod
    def _apply_change(state, change):
        path = change['path']
        parent = state
        for key in path[:-1]:
            if not isinstance(parent, dict) or key not in parent:
                raise DocumentVersionIntegrityError()
            parent = parent[key]
        if not isinstance(parent, dict):
            raise DocumentVersionIntegrityError()
        key = path[-1]
        current = parent.get(key, _MISSING)
        expected = change['previous_value'] if change['previous_exists'] else _MISSING
        if not _equal(current, expected):
            raise DocumentVersionIntegrityError()
        if change['new_exists']:
            parent[key] = deepcopy(change['new_value'])
        else:
            del parent[key]

    @classmethod
    def apply(cls, *, state, changes, validate_state=True):
        try:
            DocumentVersionValidator.validate_delta(changes)
            result = deepcopy(state)
            for change in changes:
                cls._apply_change(result, change)
            if validate_state:
                DocumentVersionValidator.validate_state(result)
            return result
        except ValidationError as exc:
            raise DocumentVersionIntegrityError() from exc