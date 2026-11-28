from contextlib import contextmanager
from copy import deepcopy

from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework.exceptions import ValidationError, NotFound, PermissionDenied

from campaignflow.documents.constants import (
    TEMPLATE_SCHEMA_VERSION, SECTION_FIELD_TYPES, DOCUMENT_TEXT_FIELD_TYPES,
    MAX_RICH_TEXT_BYTES, MAX_RICH_TEXT_NODES, MAX_RICH_TEXT_DEPTH,
    MAX_RICH_TEXT_LENGTH, MAX_DOCUMENT_CONTENT_BYTES, MAX_TEMPLATE_SECTIONS,
    RICH_TEXT_NODE_TYPES, RICH_TEXT_MARK_TYPES, RICH_TEXT_ALIGNMENTS,
    RICH_TEXT_URL_SCHEMES, RICH_TEXT_HEADING_LEVELS,
    MAX_TABLE_COLUMNS, MAX_DOCUMENT_TABLE_ROWS, MAX_DOCUMENT_TOTAL_ROWS,
    MAX_TABLE_BULK_ROWS, MAX_TABLE_BULK_CELLS, MAX_TABLE_ROW_BYTES,
    MAX_TABLE_MUTATION_BYTES, TABLE_PAGE_SIZE, TABLE_MAX_PAGE_SIZE,
    MAX_TABLE_FILTERS, MAX_TABLE_SORT_FIELDS, MAX_TABLE_FORMULA_DEPTH,
    MAX_TABLE_FORMULA_DEPENDENCIES, MAX_TABLE_FORMULA_OPERANDS,
    MAX_TABLE_FORMULA_NODES, TABLE_DECIMAL_PLACES, TABLE_MIN_COLUMN_WIDTH,
    TABLE_MAX_COLUMN_WIDTH, TABLE_DEFAULT_COLUMN_WIDTH,
    TABLE_FORMATS, TABLE_SUPPORTED_CURRENCIES,
)
from campaignflow.documents.enums import (
    DocumentSectionType, DocumentFieldType,
    TableFormulaOperation, TableAggregationType,
    TableFilterOperator, TableReferenceType,
)
from campaignflow.documents.exceptions import DocumentStructureConflict
from campaignflow.documents.generators import DocumentGenerator
from campaignflow.documents.rich_text import RichTextContent
from campaignflow.documents.validators import (
    DocumentTemplateValidator, DocumentTableValidator,
    validate_document_content,
)


class DocumentEditorConfig:

    @staticmethod
    def serialize_choices(choices):
        return [
            {"value": value, "label": label}
            for value, label in choices
        ]

    @classmethod
    def get_config(cls):
        return {
            "schema_version": TEMPLATE_SCHEMA_VERSION,
            "node_types": sorted(RICH_TEXT_NODE_TYPES),
            "mark_types": sorted(RICH_TEXT_MARK_TYPES),
            "heading_levels": sorted(RICH_TEXT_HEADING_LEVELS),
            "text_alignments": sorted(RICH_TEXT_ALIGNMENTS),
            "url_schemes": sorted(RICH_TEXT_URL_SCHEMES),
            "section_types": cls.serialize_choices(DocumentSectionType.choices),
            "field_types": cls.serialize_choices(DocumentFieldType.choices),
            "limits": {
                "max_rich_text_bytes": MAX_RICH_TEXT_BYTES,
                "max_rich_text_nodes": MAX_RICH_TEXT_NODES,
                "max_rich_text_depth": MAX_RICH_TEXT_DEPTH,
                "max_rich_text_length": MAX_RICH_TEXT_LENGTH,
                "max_document_bytes": MAX_DOCUMENT_CONTENT_BYTES,
                "max_sections": MAX_TEMPLATE_SECTIONS,
            },
            "dynamic_tables": {
                "storage": "separate",
                "formula_operations": cls.serialize_choices(
                    TableFormulaOperation.choices,
                ),
                "aggregation_types": cls.serialize_choices(
                    TableAggregationType.choices,
                ),
                "filter_operators": cls.serialize_choices(
                    TableFilterOperator.choices,
                ),
                "reference_types": cls.serialize_choices(
                    TableReferenceType.choices,
                ),
                "formats": sorted(TABLE_FORMATS),
                "supported_currencies": sorted(TABLE_SUPPORTED_CURRENCIES),
                "sortable_field_types": sorted(
                    DocumentTableValidator.SORTABLE_FIELD_TYPES,
                ),
                "limits": {
                    "max_columns": MAX_TABLE_COLUMNS,
                    "max_rows": MAX_DOCUMENT_TABLE_ROWS,
                    "max_document_rows": MAX_DOCUMENT_TOTAL_ROWS,
                    "max_bulk_rows": MAX_TABLE_BULK_ROWS,
                    "max_bulk_cells": MAX_TABLE_BULK_CELLS,
                    "max_row_bytes": MAX_TABLE_ROW_BYTES,
                    "max_mutation_bytes": MAX_TABLE_MUTATION_BYTES,
                    "default_page_size": TABLE_PAGE_SIZE,
                    "max_page_size": TABLE_MAX_PAGE_SIZE,
                    "max_filters": MAX_TABLE_FILTERS,
                    "max_sort_fields": MAX_TABLE_SORT_FIELDS,
                    "max_formula_depth": MAX_TABLE_FORMULA_DEPTH,
                    "max_formula_dependencies": MAX_TABLE_FORMULA_DEPENDENCIES,
                    "max_formula_operands": MAX_TABLE_FORMULA_OPERANDS,
                    "max_formula_nodes": MAX_TABLE_FORMULA_NODES,
                    "decimal_places": TABLE_DECIMAL_PLACES,
                    "min_column_width": TABLE_MIN_COLUMN_WIDTH,
                    "max_column_width": TABLE_MAX_COLUMN_WIDTH,
                    "default_column_width": TABLE_DEFAULT_COLUMN_WIDTH,
                },
            },
        }


class DocumentEditor:

    NON_EDITABLE_SECTION_TYPES = frozenset({
        DocumentSectionType.HEADING,
        DocumentSectionType.TABLE,
    })

    def __init__(self, *, document):
        self.document = document
        self.structure = deepcopy(document.structure_snapshot)
        self.content = deepcopy(document.content)
        self._definitions = {}
        self._generator = None

        self.rebuild_definition_index()

    def rebuild_definition_index(self):
        self._definitions = {
            section["id"]: section
            for section in self.structure["sections"]
        }

    @contextmanager
    def mutation(self):
        previous_structure = deepcopy(self.structure)
        previous_content = deepcopy(self.content)

        try:
            yield
            self.rebuild_definition_index()
            self.validate()

        except Exception:
            self.structure = previous_structure
            self.content = previous_content
            self.rebuild_definition_index()
            raise

    def get_definition(self, *, section_id):
        if not isinstance(section_id, str):
            raise ValidationError({
                "section_id": "Invalid section identifier.",
            })

        definition = self._definitions.get(section_id)

        if definition is None:
            raise NotFound("Document section not found.")

        return definition

    def get_section_value(self, *, section_id):
        self.get_definition(section_id=section_id)

        return deepcopy(self.content["sections"][section_id])

    def validate(self):
        try:
            validate_document_content(
                structure=self.structure, content=self.content,
            )

        except DjangoValidationError as exc:
            raise ValidationError({"content": exc.messages}) from exc

    def validate_definition(self, *, definition):
        try:
            DocumentTemplateValidator.validate_section(
                definition, "section",
            )

        except DjangoValidationError as exc:
            raise ValidationError({"section": exc.messages}) from exc

    @staticmethod
    def validate_confirmation(confirm):
        if type(confirm) is not bool:
            raise ValidationError({
                "confirm": "Expected a boolean.",
            })

    @staticmethod
    def require_non_table_section(definition):
        if definition["type"] == DocumentSectionType.TABLE:
            raise ValidationError(
                "Dynamic table structure must be managed through the table API.",
            )

    @staticmethod
    def require_no_read_only_fields(definition):
        if definition["type"] != DocumentSectionType.KEY_VALUE:
            return

        if any(
            not field.get("editable", True)
            for field in definition["fields"]
        ):
            raise PermissionDenied(
                "Section contains read-only fields.",
            )

    def initialize_section(self, *, definition):
        self.require_non_table_section(definition)

        if self._generator is None:
            self._generator = DocumentGenerator(
                campaign=self.document.campaign,
                populate_placeholders=False,
            )

        return self._generator.generate_section(
            section=definition,
        )

    @staticmethod
    def normalize_value(*, value, field_type):
        if field_type == DocumentFieldType.RICH_TEXT:
            try:
                return RichTextContent.normalize(value)

            except DjangoValidationError as exc:
                raise ValidationError(exc.messages) from exc

        return deepcopy(value)

    @staticmethod
    def validate_field_value(*, value, field_type, path, options=None):
        try:
            DocumentTemplateValidator.validate_default(
                value, field_type, path, options,
            )

        except DjangoValidationError as exc:
            raise ValidationError({path: exc.messages}) from exc

    def update_key_value_section(self, *, definition, value):
        if not isinstance(value, dict):
            raise ValidationError(
                "Expected an object of field values.",
            )

        section_id = definition["id"]

        current = deepcopy(
            self.content["sections"][section_id],
        )

        fields = {
            field["id"]: field
            for field in definition["fields"]
        }

        if any(not isinstance(field_id, str) for field_id in value):
            raise ValidationError("Field identifiers must be strings.")

        unknown = set(value) - set(fields)

        if unknown:
            raise ValidationError({
                field_id: "Unknown field."
                for field_id in sorted(unknown)
            })

        for field_id, new_value in value.items():
            field = fields[field_id]

            if not field.get("editable", True):
                if current[field_id] != new_value:
                    raise PermissionDenied(
                        f"Field '{field_id}' cannot be edited.",
                    )

                continue

            normalized_value = self.normalize_value(
                value=new_value, field_type=field["type"],
            )

            self.validate_field_value(
                value=normalized_value,
                field_type=field["type"],
                path=f"{section_id}.{field_id}",
                options=field.get("options"),
            )

            current[field_id] = normalized_value

        return current

    def update_checklist(self, *, definition, value):
        if not isinstance(value, dict):
            raise ValidationError("Expected a checklist object.")

        current = deepcopy(
            self.content["sections"][definition["id"]],
        )

        unknown = set(value) - set(current)

        if unknown:
            raise ValidationError("Unknown checklist items.")

        for item, checked in value.items():
            if type(checked) is not bool:
                raise ValidationError({
                    item: "Expected a boolean.",
                })

            current[item] = checked

        return current

    def _update_section(self, *, section_id, value):
        definition = self.get_definition(section_id=section_id)
        section_type = definition["type"]

        if section_type in self.NON_EDITABLE_SECTION_TYPES:
            raise ValidationError({
                section_id: "This section cannot be edited through this endpoint.",
            })

        if section_type == DocumentSectionType.KEY_VALUE:
            value = self.update_key_value_section(
                definition=definition, value=value,
            )

        elif section_type == DocumentSectionType.CHECKLIST:
            value = self.update_checklist(
                definition=definition, value=value,
            )

        elif section_type == DocumentSectionType.SELECT:
            self.validate_field_value(
                value=value,
                field_type=DocumentFieldType.CHOICE,
                path=section_id,
                options=definition["options"],
            )

        elif section_type == DocumentSectionType.MULTI_SELECT:
            if not isinstance(value, list):
                raise ValidationError({
                    section_id: "Expected a list of selected options.",
                })

            self.validate_field_value(
                value=value,
                field_type=DocumentFieldType.MULTI_SELECT,
                path=section_id,
                options=definition["options"],
            )

        elif section_type in SECTION_FIELD_TYPES:
            field_type = SECTION_FIELD_TYPES[section_type]

            value = self.normalize_value(
                value=value, field_type=field_type,
            )

            self.validate_field_value(
                value=value, field_type=field_type, path=section_id,
            )

        else:
            raise ValidationError({
                section_id: "Unsupported section type.",
            })

        self.content["sections"][section_id] = deepcopy(value)

    def update_section(self, *, section_id, value):
        with self.mutation():
            self._update_section(
                section_id=section_id, value=value,
            )

    def update_sections(self, *, sections):
        if not isinstance(sections, dict) or not sections:
            raise ValidationError({
                "sections": "At least one section is required.",
            })

        if len(sections) > MAX_TEMPLATE_SECTIONS:
            raise ValidationError({
                "sections": "Maximum section limit exceeded.",
            })

        with self.mutation():
            for section_id, value in sections.items():
                self._update_section(
                    section_id=section_id, value=value,
                )

    def add_section(self, *, definition, position=None):
        definition = deepcopy(definition)

        self.validate_definition(definition=definition)
        self.require_non_table_section(definition)

        section_id = definition["id"]

        if section_id in self._definitions:
            raise ValidationError({
                "id": "Section identifier already exists.",
            })

        sections = self.structure["sections"]

        if len(sections) >= MAX_TEMPLATE_SECTIONS:
            raise ValidationError({
                "sections": "Maximum section limit exceeded.",
            })

        if position is None:
            position = len(sections)

        if type(position) is not int or not 0 <= position <= len(sections):
            raise ValidationError({
                "position": "Invalid section position.",
            })

        with self.mutation():
            value = self.initialize_section(
                definition=definition,
            )

            self.structure["sections"].insert(
                position, definition,
            )

            self.content["sections"][section_id] = value

    def remove_section(self, *, section_id, confirm=False):
        self.validate_confirmation(confirm)

        definition = self.get_definition(
            section_id=section_id,
        )

        self.require_non_table_section(definition)
        self.require_no_read_only_fields(definition)

        if not confirm:
            raise DocumentStructureConflict(
                section_id=section_id,
                message="Section removal requires explicit confirmation.",
            )

        with self.mutation():
            self.structure["sections"] = [
                section
                for section in self.structure["sections"]
                if section["id"] != section_id
            ]

            del self.content["sections"][section_id]

    def reorder_sections(self, *, section_ids):
        if not isinstance(section_ids, list):
            raise ValidationError({
                "section_ids": "Expected a list of section identifiers.",
            })

        if any(not isinstance(section_id, str) for section_id in section_ids):
            raise ValidationError({
                "section_ids": "Section identifiers must be strings.",
            })

        if len(section_ids) != len(set(section_ids)):
            raise ValidationError({
                "section_ids": "Duplicate section identifiers.",
            })

        if set(section_ids) != set(self._definitions):
            raise ValidationError({
                "section_ids": "All document sections must be included.",
            })

        with self.mutation():
            self.structure["sections"] = [
                self._definitions[section_id]
                for section_id in section_ids
            ]

    @staticmethod
    def get_field_type(definition):
        section_type = definition["type"]

        if section_type == DocumentSectionType.SELECT:
            return DocumentFieldType.CHOICE

        if section_type == DocumentSectionType.MULTI_SELECT:
            return DocumentFieldType.MULTI_SELECT

        return SECTION_FIELD_TYPES.get(section_type)

    def convert_section_value(self, *, original, replacement, value):
        old_type = self.get_field_type(original)
        new_type = self.get_field_type(replacement)

        if old_type not in DOCUMENT_TEXT_FIELD_TYPES:
            return None, False

        if new_type not in DOCUMENT_TEXT_FIELD_TYPES:
            return None, False

        if new_type == DocumentFieldType.RICH_TEXT:
            return self.normalize_value(
                value=value, field_type=new_type,
            ), True

        if old_type == DocumentFieldType.RICH_TEXT:
            return None, False

        return deepcopy(value), True

    def preserve_key_value_fields(
        self, *, original, replacement, value, confirm,
    ):
        old_fields = {
            field["id"]: field
            for field in original["fields"]
        }

        new_fields = {
            field["id"]: field
            for field in replacement["fields"]
        }

        result = self.initialize_section(
            definition=replacement,
        )

        for field_id, old_field in old_fields.items():
            new_field = new_fields.get(field_id)

            if not old_field.get("editable", True):
                if new_field != old_field:
                    raise PermissionDenied(
                        f"Read-only field '{field_id}' cannot be modified.",
                    )

                result[field_id] = deepcopy(value[field_id])
                continue

            if new_field is None:
                if not confirm:
                    raise DocumentStructureConflict(
                        section_id=original["id"],
                        message=f"Removing field '{field_id}' requires confirmation.",
                    )

                continue

            old_value = value[field_id]

            if (
                old_field["type"] == DocumentFieldType.RICH_TEXT
                and new_field["type"] != DocumentFieldType.RICH_TEXT
            ):
                if not confirm:
                    raise DocumentStructureConflict(
                        section_id=original["id"],
                        message=f"Changing field '{field_id}' would discard rich text formatting.",
                    )

                continue

            try:
                normalized_value = self.normalize_value(
                    value=old_value,
                    field_type=new_field["type"],
                )

                DocumentTemplateValidator.validate_default(
                    normalized_value,
                    new_field["type"],
                    f"fields.{field_id}",
                    new_field.get("options"),
                )

                result[field_id] = normalized_value

            except (DjangoValidationError, ValidationError):
                if not confirm:
                    raise DocumentStructureConflict(
                        section_id=original["id"],
                        message=f"Changing field '{field_id}' would discard its value.",
                    )

        return result

    def preserve_checklist_items(
        self, *, original, replacement, value, confirm,
    ):
        removed_items = set(value) - set(replacement["items"])

        if removed_items and not confirm:
            raise DocumentStructureConflict(
                section_id=original["id"],
                message="Removing checklist items requires confirmation.",
            )

        return {
            item: value.get(item, False)
            for item in replacement["items"]
        }

    def preserve_selection_value(
        self, *, original, replacement, value, confirm,
    ):
        options = replacement["options"]

        if original["type"] == DocumentSectionType.SELECT:
            if value is None or value in options:
                return deepcopy(value)

            if not confirm:
                raise DocumentStructureConflict(
                    section_id=original["id"],
                    message="Removing the selected option requires confirmation.",
                )

            return self.initialize_section(
                definition=replacement,
            )

        removed_values = [
            item for item in value
            if item not in options
        ]

        if removed_values and not confirm:
            raise DocumentStructureConflict(
                section_id=original["id"],
                message="Removing selected options requires confirmation.",
            )

        return [
            item for item in value
            if item in options
        ]

    def preserve_section_value(
        self, *, original, replacement, value, confirm,
    ):
        section_type = original["type"]

        if section_type == DocumentSectionType.KEY_VALUE:
            return self.preserve_key_value_fields(
                original=original,
                replacement=replacement,
                value=value,
                confirm=confirm,
            )

        if section_type == DocumentSectionType.CHECKLIST:
            return self.preserve_checklist_items(
                original=original,
                replacement=replacement,
                value=value,
                confirm=confirm,
            )

        if section_type in {
            DocumentSectionType.SELECT,
            DocumentSectionType.MULTI_SELECT,
        }:
            return self.preserve_selection_value(
                original=original,
                replacement=replacement,
                value=value,
                confirm=confirm,
            )

        field_type = self.get_field_type(replacement)

        if field_type is None:
            return deepcopy(value)

        try:
            normalized_value = self.normalize_value(
                value=value, field_type=field_type,
            )

            DocumentTemplateValidator.validate_default(
                normalized_value,
                field_type,
                f"sections.{original['id']}",
                replacement.get("options"),
            )

            return normalized_value

        except (DjangoValidationError, ValidationError):
            if not confirm:
                raise DocumentStructureConflict(
                    section_id=original["id"],
                    message="Changing section definition would discard its value.",
                )

            return self.initialize_section(
                definition=replacement,
            )

    def update_definition(
        self, *, section_id, definition, confirm=False,
    ):
        self.validate_confirmation(confirm)

        original = self.get_definition(
            section_id=section_id,
        )

        if not isinstance(definition, dict):
            raise ValidationError({
                "definition": "Expected a section definition object.",
            })

        replacement = deepcopy(definition)

        if replacement.get("id") != section_id:
            raise ValidationError({
                "id": "Section identifier cannot be changed.",
            })

        self.require_non_table_section(original)
        self.validate_definition(definition=replacement)
        self.require_non_table_section(replacement)

        old_value = self.get_section_value(
            section_id=section_id,
        )

        if original["type"] != replacement["type"]:
            self.require_no_read_only_fields(original)

        with self.mutation():
            if original["type"] == replacement["type"]:
                new_value = self.preserve_section_value(
                    original=original,
                    replacement=replacement,
                    value=old_value,
                    confirm=confirm,
                )

            else:
                new_value, compatible = self.convert_section_value(
                    original=original,
                    replacement=replacement,
                    value=old_value,
                )

                if not compatible:
                    if not confirm:
                        raise DocumentStructureConflict(
                            section_id=section_id,
                            message="Changing section type requires confirmation.",
                        )

                    new_value = self.initialize_section(
                        definition=replacement,
                    )

                else:
                    field_type = self.get_field_type(replacement)

                    self.validate_field_value(
                        value=new_value,
                        field_type=field_type,
                        path=section_id,
                        options=replacement.get("options"),
                    )

            index = next(
                index
                for index, section in enumerate(self.structure["sections"])
                if section["id"] == section_id
            )

            self.structure["sections"][index] = replacement
            self.content["sections"][section_id] = new_value