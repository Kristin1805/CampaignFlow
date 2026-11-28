from copy import deepcopy
from uuid import uuid4

from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework.exceptions import ValidationError

from campaignflow.documents.constants import (
    SECTION_FIELD_TYPES, MAX_DOCUMENT_TABLE_ROWS,
    MAX_DOCUMENT_TOTAL_ROWS,
)
from campaignflow.documents.enums import DocumentSectionType, DocumentFieldType
from campaignflow.documents.resolvers import DocumentPlaceholderResolver
from campaignflow.documents.rich_text import RichTextContent
from campaignflow.documents.validators import (
    DocumentTemplateValidator, DocumentTableValidator,
    validate_document_content,
)


class DocumentGenerator:

    def __init__(self, *, campaign, populate_placeholders=True, period_start=None, period_end=None):
        self.resolver = DocumentPlaceholderResolver(
            campaign=campaign,
            period_start=period_start,
            period_end=period_end,
        )

        self.populate_placeholders = populate_placeholders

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

    def resolve_placeholder(self, *, key):
        if not self.populate_placeholders:
            return None

        value = self.resolver.resolve(key=key)

        if self.is_empty(value):
            self.unresolved_placeholders.add(key)
            return None

        self.resolved_placeholders.add(key)

        return value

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
            self.warnings.append({
                "path": path,
                "message": "Source value is incompatible with the field type.",
            })

            return False

    def generate_field(self, *, definition, path, source=None):
        field_type = definition["type"]

        if field_type == DocumentFieldType.CALCULATED:
            return None

        value = deepcopy(
            definition.get("default", self.get_empty_value(field_type)),
        )

        candidate = None
        placeholder = definition.get("placeholder")

        if self.populate_placeholders:
            if placeholder:
                candidate = self.resolve_placeholder(key=placeholder)

            elif source is not None:
                candidate = source.get(definition["id"])

        if field_type == DocumentFieldType.RICH_TEXT:
            value = RichTextContent.normalize(value)

            if isinstance(candidate, str):
                candidate = RichTextContent.from_plain_text(candidate)

        if not self.is_empty(candidate):
            if self.validate_generated_value(
                value=candidate, definition=definition, path=path,
            ):
                value = deepcopy(candidate)

        if self.is_empty(value):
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

    def generate_table_row(self, *, section, source, position):
        if not isinstance(source, dict):
            raise ValidationError({
                "content": (
                    f"Table '{section['id']}' source "
                    "must contain objects."
                ),
            })

        row_id = str(uuid4())
        values = {}

        for column in section["columns"]:
            column_id = column["id"]
            path = f"{section['id']}.rows.{row_id}.{column_id}"

            values[column_id] = self.generate_field(
                definition=column,
                path=path,
                source=source,
            )

        DocumentTableValidator.validate_row(
            columns=section["columns"],
            values=values,
        )

        return {
            "id": row_id,
            "values": values,
            "position": position,
        }

    def generate_table(self, *, section):
        section_id = section["id"]
        sources = self.get_table_sources(section=section)

        self.validate_table_row_count(
            section_id=section_id,
            row_count=len(sources),
        )

        rows = [
            self.generate_table_row(
                section=section,
                source=source,
                position=position,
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

            tables[section["id"]] = {
                "columns": deepcopy(section["columns"]),
                "settings": {},
                "rows": self.generate_table(section=section),
            }

        return tables

    def generate_section(self, *, section):
        section_id = section["id"]
        section_type = section["type"]

        if section_type == DocumentSectionType.TABLE:
            return None

        if section_type == DocumentSectionType.HEADING:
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
            "resolved_placeholders": sorted(self.resolved_placeholders),
            "unresolved_placeholders": sorted(self.unresolved_placeholders),
            "empty_fields": deepcopy(self.empty_fields),
            "warnings": deepcopy(self.warnings),
        }