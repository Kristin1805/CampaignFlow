from collections import defaultdict
from copy import deepcopy
from uuid import uuid4

from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework.exceptions import ValidationError

from campaignflow.documents.constants import (
    SECTION_FIELD_TYPES,
    MAX_DOCUMENT_TABLE_ROWS,
    MAX_DOCUMENT_TOTAL_ROWS,
)
from campaignflow.documents.enums import (
    DocumentSectionType,
    DocumentFieldType,
)
from campaignflow.documents.formulas import TableFormulaEngine
from campaignflow.documents.resolvers import DocumentPlaceholderResolver
from campaignflow.documents.rich_text import RichTextContent
from campaignflow.documents.selectors import DocumentReferenceSelector
from campaignflow.documents.validators import (
    DocumentTemplateValidator,
    DocumentTableValidator,
    validate_document_content,
)


class DocumentGenerator:

    def __init__(self, *, campaign, populate_placeholders=True, period_start=None, period_end=None):
        self.campaign = campaign
        self.workspace = campaign.workspace
        self.populate_placeholders = populate_placeholders

        self.resolver = DocumentPlaceholderResolver(
            campaign=campaign,
            period_start=period_start,
            period_end=period_end,
        )

        self.resolved_placeholders = set()
        self.unresolved_placeholders = set()
        self.empty_fields = []
        self.warnings = []

        self.total_generated_rows = 0

    def reset(self):
        self.resolved_placeholders.clear()
        self.unresolved_placeholders.clear()
        self.empty_fields.clear()
        self.warnings.clear()
        self.resolver.cache.clear()

        self.total_generated_rows = 0

    @staticmethod
    def is_empty(value):
        if isinstance(value, dict) and value.get("type") == "doc":
            return RichTextContent.is_empty(value)

        return value is None or value == "" or value == [] or value == {}

    @staticmethod
    def get_empty_value(field_type):
        if field_type == DocumentFieldType.RICH_TEXT:
            return RichTextContent.empty()

        if field_type in {
            DocumentFieldType.TEXT,
            DocumentFieldType.LONG_TEXT,
        }:
            return ""

        if field_type == DocumentFieldType.BOOLEAN:
            return False

        if field_type == DocumentFieldType.MULTI_SELECT:
            return []

        return None

    def record_empty_field(self, *, path, required=False):
        self.empty_fields.append({
            "path": path,
            "required": required,
        })

    def record_warning(self, *, path, message):
        self.warnings.append({
            "path": path,
            "message": message,
        })

    def resolve_placeholder(self, *, key):
        if not self.populate_placeholders:
            return None

        value = self.resolver.resolve(key=key)

        if self.is_empty(value):
            self.unresolved_placeholders.add(key)
            return None

        self.resolved_placeholders.add(key)

        return value

    @staticmethod
    def normalize_value(*, value, field_type):
        if field_type == DocumentFieldType.RICH_TEXT:
            return RichTextContent.normalize(value)

        return deepcopy(value)

    def validate_generated_value(self, *, value, definition, path):
        try:
            DocumentTemplateValidator.validate_default(
                value,
                definition["type"],
                path,
                definition.get("options"),
            )

            return True

        except DjangoValidationError:
            self.record_warning(
                path=path,
                message="Source value is incompatible with the field type.",
            )

            return False

    def generate_field(self, *, definition, path, source=None, track_empty=True):
        field_type = definition["type"]

        if field_type == DocumentFieldType.CALCULATED:
            return None

        value = self.normalize_value(
            value=definition.get(
                "default", self.get_empty_value(field_type),
            ),
            field_type=field_type,
        )

        candidate = None
        placeholder = definition.get("placeholder")

        if self.populate_placeholders:
            if placeholder:
                candidate = self.resolve_placeholder(key=placeholder)

            elif source is not None:
                candidate = source.get(definition["id"])

        if not self.is_empty(candidate):
            if self.validate_generated_value(
                value=candidate, definition=definition, path=path,
            ):
                value = self.normalize_value(
                    value=candidate, field_type=field_type,
                )

        if track_empty and self.is_empty(value):
            self.record_empty_field(
                path=path,
                required=definition.get("required", False),
            )

        return value

    def validate_table_row_count(self, *, section_id, row_count):
        if row_count > MAX_DOCUMENT_TABLE_ROWS:
            raise ValidationError({
                "content": (
                    f"Table '{section_id}' exceeds the maximum "
                    f"allowed number of rows ({MAX_DOCUMENT_TABLE_ROWS})."
                ),
            })

        if self.total_generated_rows + row_count > MAX_DOCUMENT_TOTAL_ROWS:
            raise ValidationError({
                "content": (
                    "Document exceeds the maximum allowed number "
                    f"of table rows ({MAX_DOCUMENT_TOTAL_ROWS})."
                ),
            })

    def get_table_sources(self, *, section):
        placeholder = section.get("placeholder")

        if not placeholder or not self.populate_placeholders:
            return []

        sources = self.resolve_placeholder(key=placeholder)

        if sources is None:
            return []

        if not isinstance(sources, list):
            raise ValidationError({
                "content": (
                    f"Placeholder '{placeholder}' must resolve "
                    "to a collection."
                ),
            })

        return sources

    @staticmethod
    def prepare_table_schema(*, section):
        columns = deepcopy(section["columns"])

        formulas = DocumentTableValidator.get_formulas(
            columns=columns,
            settings={},
        )

        for column in columns:
            column.pop("formula", None)

        settings = {}

        if formulas:
            settings["formulas"] = deepcopy(formulas)

        DocumentTableValidator.validate_columns(
            columns=columns,
            settings=settings,
            require_formulas=True,
        )

        return columns, settings

    @staticmethod
    def get_formula_engine(*, columns, settings):
        formulas = settings.get("formulas", {})

        if not formulas:
            return None

        return TableFormulaEngine(
            columns=columns,
            formulas=formulas,
        )

    def generate_table_row(self, *, section, source, position, columns=None):
        if not isinstance(source, dict):
            raise ValidationError({
                "content": (
                    f"Table '{section['id']}' source "
                    "must contain objects."
                ),
            })

        if columns is None:
            columns = section["columns"]

        row_id = str(uuid4())
        values = {}

        for column in columns:
            column_id = column["id"]
            path = f"{section['id']}.rows.{row_id}.{column_id}"

            values[column_id] = self.generate_field(
                definition=column,
                path=path,
                source=source,
                track_empty=False,
            )

        DocumentTableValidator.validate_row(
            columns=columns,
            values=values,
        )

        return {
            "id": row_id,
            "values": values,
            "position": position,
        }

    def generate_table(self, *, section, columns=None):
        section_id = section["id"]
        sources = self.get_table_sources(section=section)

        if columns is None:
            columns = section["columns"]

        self.validate_table_row_count(
            section_id=section_id,
            row_count=len(sources),
        )

        rows = [
            self.generate_table_row(
                section=section,
                source=source,
                position=position,
                columns=columns,
            )
            for position, source in enumerate(sources)
        ]

        self.total_generated_rows += len(rows)

        if not rows:
            self.record_empty_field(
                path=section_id,
                required=section.get("required", False),
            )

        return rows

    def generate_tables(self, *, sections):
        tables = {}

        for section in sections:
            if section["type"] != DocumentSectionType.TABLE:
                continue

            columns, settings = self.prepare_table_schema(
                section=section,
            )

            tables[section["id"]] = {
                "columns": columns,
                "settings": settings,
                "rows": self.generate_table(
                    section=section,
                    columns=columns,
                ),
            }

        self.validate_table_references(tables=tables)
        self.finalize_table_rows(tables=tables)

        return tables

    @staticmethod
    def collect_table_references(*, tables):
        references = defaultdict(set)

        for table in tables.values():
            reference_columns = [
                column
                for column in table["columns"]
                if column["type"] == DocumentFieldType.REFERENCE
            ]

            if not reference_columns:
                continue

            for row in table["rows"]:
                values = row["values"]

                for column in reference_columns:
                    value = values.get(column["id"])

                    if value is None:
                        continue

                    references[column["reference_type"]].add(
                        str(value),
                    )

        return references

    def get_existing_references(self, *, references):
        existing_references = {}

        for reference_type, reference_ids in references.items():
            existing_references[reference_type] = (
                DocumentReferenceSelector.get_existing_ids(
                    workspace=self.workspace,
                    reference_type=reference_type,
                    reference_ids=reference_ids,
                )
            )

        return existing_references

    def validate_table_references(self, *, tables):
        references = self.collect_table_references(tables=tables)

        if not references:
            return

        existing_references = self.get_existing_references(
            references=references,
        )

        for section_id, table in tables.items():
            reference_columns = [
                column
                for column in table["columns"]
                if column["type"] == DocumentFieldType.REFERENCE
            ]

            if not reference_columns:
                continue

            for row in table["rows"]:
                values = row["values"]

                for column in reference_columns:
                    column_id = column["id"]
                    reference_type = column["reference_type"]
                    value = values.get(column_id)

                    if value is None:
                        continue

                    valid_ids = existing_references.get(
                        reference_type, set(),
                    )

                    if str(value) not in valid_ids:
                        values[column_id] = None

                        self.record_warning(
                            path=f"{section_id}.rows.{row['id']}.{column_id}",
                            message=(
                                "Reference is unavailable in the "
                                "current workspace."
                            ),
                        )

    def finalize_table_rows(self, *, tables):
        for section_id, table in tables.items():
            columns = table["columns"]

            engine = self.get_formula_engine(
                columns=columns,
                settings=table["settings"],
            )

            for row in table["rows"]:
                values = row["values"]

                if engine is not None:
                    values = engine.recalculate(values=values)

                DocumentTableValidator.validate_row(
                    columns=columns,
                    values=values,
                )

                row["values"] = values

                for column in columns:
                    column_id = column["id"]

                    if self.is_empty(values.get(column_id)):
                        self.record_empty_field(
                            path=f"{section_id}.rows.{row['id']}.{column_id}",
                            required=column.get("required", False),
                        )

    def generate_section(self, *, section):
        section_id = section["id"]
        section_type = section["type"]

        if section_type in {
            DocumentSectionType.TABLE,
            DocumentSectionType.HEADING,
        }:
            return None

        if section_type == DocumentSectionType.KEY_VALUE:
            return {
                field["id"]: self.generate_field(
                    definition=field,
                    path=f"{section_id}.{field['id']}",
                )
                for field in section["fields"]
            }

        if section_type == DocumentSectionType.CHECKLIST:
            return {
                item: False
                for item in section["items"]
            }

        if section_type in SECTION_FIELD_TYPES:
            return self.generate_field(
                definition={
                    **section,
                    "type": SECTION_FIELD_TYPES[section_type],
                },
                path=section_id,
            )

        raise ValidationError({
            "structure": f"Unsupported section type: {section_type}",
        })

    def generate_content(self, *, snapshot):
        return {
            "schema_version": snapshot["schema_version"],
            "sections": {
                section["id"]: self.generate_section(section=section)
                for section in snapshot["sections"]
            },
        }

    def generate(self, *, structure):
        self.reset()

        snapshot = deepcopy(structure)

        try:
            DocumentTemplateValidator.validate(snapshot)

            content = self.generate_content(snapshot=snapshot)

            validate_document_content(
                structure=snapshot,
                content=content,
            )

            tables = self.generate_tables(
                sections=snapshot["sections"],
            )

        except DjangoValidationError as exc:
            raise ValidationError({
                "content": exc.messages,
            }) from exc

        return {
            "structure_snapshot": snapshot,
            "content": content,
            "tables": tables,
            "resolved_placeholders": sorted(
                self.resolved_placeholders,
            ),
            "unresolved_placeholders": sorted(
                self.unresolved_placeholders,
            ),
            "empty_fields": deepcopy(self.empty_fields),
            "warnings": deepcopy(self.warnings),
        }