from copy import deepcopy

from campaignflow.documents import constants as C
from campaignflow.documents.changes import _MISSING, _equal
from campaignflow.documents.enums import DocumentVersionChangeType as ChangeType, DocumentVersionEntityType as EntityType, DocumentSectionType
from campaignflow.documents.exceptions import DocumentVersionComparisonError, DocumentVersionLimitExceeded
from campaignflow.documents.selectors import DocumentVersionSelector
from campaignflow.documents.validators import DocumentTableValidator, validate_json_size
from campaignflow.documents.versioning import DocumentVersionService


class DocumentComparisonBuilder:
    """Build bounded, read-only comparisons between historical document states."""

    def __init__(self, *, document_id):
        self.document_id = str(document_id)
        self.changes = []
        self.payload_size = 2
        self.summary = {"total": 0, "created": 0, "updated": 0, "deleted": 0, "reordered": 0, "by_entity": {}}

    @staticmethod
    def get_operation(*, previous, new, reorder=False):
        if previous is _MISSING:
            return ChangeType.CREATE
        if new is _MISSING:
            return ChangeType.DELETE
        return ChangeType.REORDER if reorder else ChangeType.UPDATE

    @staticmethod
    def get_keys(previous, new):
        return sorted(previous.keys() | new.keys())

    @staticmethod
    def get_definitions(items):
        return {item["id"]: item for item in items}

    def add(self, *, entity_type, entity_id, path, previous=_MISSING, new=_MISSING, parent_entity_id="", section_id="", table_id=None, row_id=None, column_id="", field_name="", reorder=False):
        if _equal(previous, new):
            return

        operation = self.get_operation(previous=previous, new=new, reorder=reorder)

        if len(self.changes) >= C.MAX_DOCUMENT_VERSION_COMPARISON_CHANGES:
            raise DocumentVersionLimitExceeded(limit=C.MAX_DOCUMENT_VERSION_COMPARISON_CHANGES, actual=len(self.changes) + 1, resource="comparison_changes", document_id=self.document_id)

        change = {
            "sequence": len(self.changes) + 1,
            "entity_type": str(entity_type),
            "operation_type": str(operation),
            "entity_id": str(entity_id),
            "parent_entity_id": str(parent_entity_id),
            "section_id": section_id,
            "table_id": str(table_id) if table_id is not None else None,
            "row_id": str(row_id) if row_id is not None else None,
            "column_id": column_id,
            "field_name": field_name,
            "path": list(path),
            "previous_exists": previous is not _MISSING,
            "new_exists": new is not _MISSING,
            "previous_value": previous if previous is not _MISSING else None,
            "new_value": new if new is not _MISSING else None,
        }

        from django.core.exceptions import ValidationError

        try:
            change_size = validate_json_size(change, C.MAX_DOCUMENT_VERSION_COMPARISON_RESPONSE_BYTES, "comparison.change")
        except ValidationError as exc:
            raise DocumentVersionLimitExceeded(limit=C.MAX_DOCUMENT_VERSION_COMPARISON_RESPONSE_BYTES, resource="comparison_bytes", document_id=self.document_id) from exc

        total_size = self.payload_size + change_size + bool(self.changes)

        if total_size > C.MAX_DOCUMENT_VERSION_COMPARISON_RESPONSE_BYTES:
            raise DocumentVersionLimitExceeded(limit=C.MAX_DOCUMENT_VERSION_COMPARISON_RESPONSE_BYTES, actual=total_size, resource="comparison_bytes", document_id=self.document_id)

        self.changes.append(deepcopy(change))
        self.payload_size = total_size
        self.summary["total"] += 1

        counter = {
            ChangeType.CREATE: "created",
            ChangeType.UPDATE: "updated",
            ChangeType.DELETE: "deleted",
            ChangeType.REORDER: "reordered",
        }[operation]

        self.summary[counter] += 1

        entity_summary = self.summary["by_entity"].setdefault(str(entity_type), {"total": 0, "created": 0, "updated": 0, "deleted": 0, "reordered": 0})
        entity_summary["total"] += 1
        entity_summary[counter] += 1

    def compare_properties(self, *, previous, new, path, entity_type, entity_id, excluded_fields=None, **identity):
        excluded_fields = set(excluded_fields or ())

        for field in self.get_keys(previous, new):
            if field in excluded_fields:
                continue

            self.add(entity_type=entity_type, entity_id=entity_id, path=path + [field], field_name=field, previous=previous.get(field, _MISSING), new=new.get(field, _MISSING), **identity)

    def compare_order(self, *, previous, new, path, entity_type, entity_id, **identity):
        previous_ids = set(previous)
        new_ids = set(new)
        common_ids = previous_ids & new_ids

        previous_order = [item for item in previous if item in common_ids]
        new_order = [item for item in new if item in common_ids]

        self.add(entity_type=entity_type, entity_id=entity_id, path=path, previous=previous_order, new=new_order, reorder=True, **identity)

    def compare_metadata(self, *, previous, new):
        for field in C.DOCUMENT_VERSION_METADATA_FIELDS:
            self.add(entity_type=EntityType.METADATA, entity_id=self.document_id, path=["metadata", field], field_name=field, previous=previous.get(field, _MISSING), new=new.get(field, _MISSING))

    def compare_field_definitions(self, *, section_id, previous, new):
        before = self.get_definitions(previous)
        after = self.get_definitions(new)

        for field_id in self.get_keys(before, after):
            old_field = before.get(field_id, _MISSING)
            new_field = after.get(field_id, _MISSING)
            path = ["structure", "sections", section_id, "fields", field_id]
            identity = {"section_id": section_id, "parent_entity_id": section_id}

            if old_field is _MISSING or new_field is _MISSING:
                self.add(entity_type=EntityType.FIELD_DEFINITION, entity_id=field_id, path=path, previous=old_field, new=new_field, **identity)
                continue

            self.compare_properties(previous=old_field, new=new_field, path=path, entity_type=EntityType.FIELD_DEFINITION, entity_id=field_id, excluded_fields={"id"}, **identity)

        self.compare_order(previous=list(before), new=list(after), path=["structure", "sections", section_id, "field_order"], entity_type=EntityType.SECTION_DEFINITION, entity_id=section_id, section_id=section_id, parent_entity_id=self.document_id, field_name="field_order")

    def compare_structure(self, *, previous, new):
        before = self.get_definitions(previous["sections"])
        after = self.get_definitions(new["sections"])

        for section_id in self.get_keys(before, after):
            old_section = before.get(section_id, _MISSING)
            new_section = after.get(section_id, _MISSING)
            path = ["structure", "sections", section_id]
            identity = {"section_id": section_id, "parent_entity_id": self.document_id}

            if old_section is _MISSING or new_section is _MISSING:
                self.add(entity_type=EntityType.SECTION_DEFINITION, entity_id=section_id, path=path, previous=old_section, new=new_section, **identity)
                continue

            self.compare_properties(previous=old_section, new=new_section, path=path, entity_type=EntityType.SECTION_DEFINITION, entity_id=section_id, excluded_fields={"id", "fields", "columns"}, **identity)

            self.compare_field_definitions(section_id=section_id, previous=old_section.get("fields", []), new=new_section.get("fields", []))

        self.compare_order(previous=list(before), new=list(after), path=["structure", "section_order"], entity_type=EntityType.STRUCTURE, entity_id=self.document_id, field_name="section_order")

    def compare_content(self, *, previous, new, previous_structure, new_structure):
        before = previous["sections"]
        after = new["sections"]
        before_definitions = self.get_definitions(previous_structure["sections"])
        after_definitions = self.get_definitions(new_structure["sections"])

        for section_id in self.get_keys(before, after):
            old_value = before.get(section_id, _MISSING)
            new_value = after.get(section_id, _MISSING)
            path = ["content", "sections", section_id]
            identity = {"section_id": section_id, "parent_entity_id": self.document_id}

            old_type = before_definitions.get(section_id, {}).get("type")
            new_type = after_definitions.get(section_id, {}).get("type")

            if old_type == new_type == DocumentSectionType.TABLE:
                continue

            if old_value is _MISSING or new_value is _MISSING or old_type != new_type:
                self.add(entity_type=EntityType.SECTION, entity_id=section_id, path=path, previous=old_value, new=new_value, **identity)
                continue

            if old_type in {DocumentSectionType.KEY_VALUE, DocumentSectionType.CHECKLIST}:
                entity_type = EntityType.FIELD if old_type == DocumentSectionType.KEY_VALUE else EntityType.CHECKLIST_ITEM

                for field_id in self.get_keys(old_value, new_value):
                    self.add(entity_type=entity_type, entity_id=field_id, path=path + [field_id], section_id=section_id, parent_entity_id=section_id, previous=old_value.get(field_id, _MISSING), new=new_value.get(field_id, _MISSING))

                continue

            self.add(entity_type=EntityType.SECTION, entity_id=section_id, path=path, previous=old_value, new=new_value, **identity)

    def compare_columns(self, *, table_id, section_id, previous, new):
        before = self.get_definitions(previous)
        after = self.get_definitions(new)

        for column_id in self.get_keys(before, after):
            old_column = before.get(column_id, _MISSING)
            new_column = after.get(column_id, _MISSING)
            path = ["tables", table_id, "columns", column_id]
            identity = {"table_id": table_id, "section_id": section_id, "column_id": column_id, "parent_entity_id": table_id}

            if old_column is _MISSING or new_column is _MISSING:
                old_definition = {key: value for key, value in old_column.items() if key != "formula"} if old_column is not _MISSING else _MISSING
                new_definition = {key: value for key, value in new_column.items() if key != "formula"} if new_column is not _MISSING else _MISSING

                self.add(entity_type=EntityType.COLUMN, entity_id=column_id, path=path, previous=old_definition, new=new_definition, **identity)
                continue

            self.compare_properties(previous=old_column, new=new_column, path=path, entity_type=EntityType.COLUMN, entity_id=column_id, excluded_fields={"id", "formula"}, **identity)

        self.compare_order(previous=list(before), new=list(after), path=["tables", table_id, "column_order"], entity_type=EntityType.TABLE, entity_id=table_id, table_id=table_id, section_id=section_id, parent_entity_id=self.document_id, field_name="column_order")

    def compare_formulas(self, *, table_id, section_id, previous, new):
        for column_id in self.get_keys(previous, new):
            self.add(entity_type=EntityType.FORMULA, entity_id=column_id, parent_entity_id=table_id, table_id=table_id, section_id=section_id, column_id=column_id, path=["tables", table_id, "formulas", column_id], previous=previous.get(column_id, _MISSING), new=new.get(column_id, _MISSING))

    def compare_table_settings(self, *, table_id, section_id, previous, new):
        self.compare_properties(previous=previous, new=new, path=["tables", table_id, "settings"], entity_type=EntityType.TABLE_SETTINGS, entity_id=table_id, excluded_fields={"formulas"}, table_id=table_id, section_id=section_id, parent_entity_id=table_id)

    def compare_cells(self, *, table_id, section_id, row_id, previous, new):
        for column_id in self.get_keys(previous, new):
            self.add(entity_type=EntityType.CELL, entity_id=row_id, parent_entity_id=row_id, table_id=table_id, section_id=section_id, row_id=row_id, column_id=column_id, path=["tables", table_id, "rows", row_id, "values", column_id], previous=previous.get(column_id, _MISSING), new=new.get(column_id, _MISSING))

    @staticmethod
    def get_row_summary(row):
        return {"id": row["id"], "position": row["position"], "values": row["values"]}

    def compare_rows(self, *, table_id, section_id, previous, new):
        for row_id in self.get_keys(previous, new):
            old_row = previous.get(row_id, _MISSING)
            new_row = new.get(row_id, _MISSING)
            path = ["tables", table_id, "rows", row_id]
            identity = {"table_id": table_id, "section_id": section_id, "row_id": row_id, "parent_entity_id": table_id}

            if old_row is _MISSING or new_row is _MISSING:
                self.add(entity_type=EntityType.ROW, entity_id=row_id, path=path, previous=self.get_row_summary(old_row) if old_row is not _MISSING else _MISSING, new=self.get_row_summary(new_row) if new_row is not _MISSING else _MISSING, **identity)
                continue

            self.compare_cells(table_id=table_id, section_id=section_id, row_id=row_id, previous=old_row["values"], new=new_row["values"])

        common_ids = previous.keys() & new.keys()
        previous_order = sorted(common_ids, key=lambda row_id: (previous[row_id]["position"], row_id))
        new_order = sorted(common_ids, key=lambda row_id: (new[row_id]["position"], row_id))

        self.compare_order(previous=previous_order, new=new_order, path=["tables", table_id, "row_order"], entity_type=EntityType.TABLE, entity_id=table_id, table_id=table_id, section_id=section_id, parent_entity_id=self.document_id, field_name="row_order")

    @staticmethod
    def get_table_summary(table):
        return {
            "id": table["id"],
            "section_id": table["section_id"],
            "column_count": len(table["columns"]),
            "row_count": len(table["rows"]),
        }

    def compare_tables(self, *, previous, new):
        for table_id in self.get_keys(previous, new):
            old_table = previous.get(table_id, _MISSING)
            new_table = new.get(table_id, _MISSING)
            table = new_table if new_table is not _MISSING else old_table
            section_id = table["section_id"]
            path = ["tables", table_id]
            identity = {"table_id": table_id, "section_id": section_id, "parent_entity_id": self.document_id}

            if old_table is _MISSING or new_table is _MISSING:
                self.add(entity_type=EntityType.TABLE, entity_id=table_id, path=path, previous=self.get_table_summary(old_table) if old_table is not _MISSING else _MISSING, new=self.get_table_summary(new_table) if new_table is not _MISSING else _MISSING, **identity)

            before = old_table if old_table is not _MISSING else {"columns": [], "settings": {}, "rows": {}}
            after = new_table if new_table is not _MISSING else {"columns": [], "settings": {}, "rows": {}}

            if old_table is not _MISSING and new_table is not _MISSING:
                self.add(entity_type=EntityType.TABLE, entity_id=table_id, path=path + ["section_id"], field_name="section_id", previous=old_table["section_id"], new=new_table["section_id"], **identity)

            self.compare_columns(table_id=table_id, section_id=section_id, previous=before["columns"], new=after["columns"])
            self.compare_table_settings(table_id=table_id, section_id=section_id, previous=before["settings"], new=after["settings"])

            previous_formulas = DocumentTableValidator.get_formulas(columns=before["columns"], settings=before["settings"])
            new_formulas = DocumentTableValidator.get_formulas(columns=after["columns"], settings=after["settings"])

            self.compare_formulas(table_id=table_id, section_id=section_id, previous=previous_formulas, new=new_formulas)
            self.compare_rows(table_id=table_id, section_id=section_id, previous=before["rows"], new=after["rows"])

    def build(self):
        return {
            "has_changes": bool(self.changes),
            "change_count": len(self.changes),
            "summary": deepcopy(self.summary),
            "changes": self.changes,
        }


class DocumentVersionComparisonService:
    """Compare immutable versions without modifying live or historical data."""

    @staticmethod
    def serialize_version(version):
        return {
            "id": str(version.id),
            "version_number": version.version_number,
            "document_revision": version.document_revision,
            "operation_type": version.operation_type,
            "storage_type": version.storage_type,
            "created_at": version.created_at.isoformat(),
            "created_by_id": str(version.created_by_id) if version.created_by_id is not None else None,
            "summary": version.summary,
        }

    @classmethod
    def compare_states(cls, *, document_id, previous, new):
        if previous["schema_version"] != new["schema_version"]:
            raise DocumentVersionComparisonError(document_id=document_id, message="Document states use incompatible history schemas.")

        builder = DocumentComparisonBuilder(document_id=document_id)

        builder.compare_metadata(previous=previous["metadata"], new=new["metadata"])
        builder.compare_structure(previous=previous["structure"], new=new["structure"])
        builder.compare_content(previous=previous["content"], new=new["content"], previous_structure=previous["structure"], new_structure=new["structure"])
        builder.compare_tables(previous=previous["tables"], new=new["tables"])

        return builder.build()

    @staticmethod
    def paginate_changes(*, result, page=1, page_size=C.DOCUMENT_VERSION_COMPARISON_PAGE_SIZE):
        if type(page) is not int or page < 1:
            raise DocumentVersionComparisonError(message="Page must be a positive integer.")

        if type(page_size) is not int or not 1 <= page_size <= C.DOCUMENT_VERSION_COMPARISON_MAX_PAGE_SIZE:
            raise DocumentVersionComparisonError(message="Invalid comparison page size.")

        count = result["change_count"]
        total_pages = (count + page_size - 1) // page_size
        offset = (page - 1) * page_size

        return {
            **result,
            "changes": result["changes"][offset:offset + page_size],
            "pagination": {
                "page": page,
                "page_size": page_size,
                "count": count,
                "total_pages": total_pages,
                "has_next": page < total_pages,
                "has_previous": page > 1 and total_pages > 0,
            },
        }

    @classmethod
    def compare(cls, *, workspace, document_id, source_version_id, target_version_id, page=1, page_size=C.DOCUMENT_VERSION_COMPARISON_PAGE_SIZE):
        source = DocumentVersionSelector.get_version(workspace=workspace, document_id=document_id, version_id=source_version_id)
        target = DocumentVersionSelector.get_version(workspace=workspace, document_id=document_id, version_id=target_version_id)

        DocumentVersionService.check_schema(source)
        DocumentVersionService.check_schema(target)

        if source.schema_version != target.schema_version:
            raise DocumentVersionComparisonError(document_id=document_id, source_version_id=source.id, target_version_id=target.id, message="Document versions use incompatible history schemas.")

        if source.id == target.id:
            result = DocumentComparisonBuilder(document_id=document_id).build()
        else:
            previous = DocumentVersionService.reconstruct(workspace=workspace, document_id=document_id, version_id=source.id)
            new = DocumentVersionService.reconstruct(workspace=workspace, document_id=document_id, version_id=target.id)

            result = cls.compare_states(document_id=document_id, previous=previous, new=new)

        return {
            "document_id": str(document_id),
            "source_version": cls.serialize_version(source),
            "target_version": cls.serialize_version(target),
            **cls.paginate_changes(result=result, page=page, page_size=page_size),
        }