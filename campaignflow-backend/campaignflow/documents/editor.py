from copy import deepcopy

from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework.exceptions import ValidationError, NotFound, PermissionDenied

from campaignflow.documents.constants import (
    SECTION_FIELD_TYPES,
    DOCUMENT_TEXT_FIELD_TYPES,
    MAX_RICH_TEXT_BYTES,
    MAX_RICH_TEXT_NODES,
    MAX_RICH_TEXT_DEPTH,
    MAX_RICH_TEXT_LENGTH,
    MAX_DOCUMENT_CONTENT_BYTES,
    MAX_TEMPLATE_SECTIONS,
    RICH_TEXT_NODE_TYPES,
    RICH_TEXT_MARK_TYPES,
    RICH_TEXT_ALIGNMENTS,
    RICH_TEXT_URL_SCHEMES,
    RICH_TEXT_HEADING_LEVELS,
)
from campaignflow.documents.enums import (
    DocumentSectionType,
    DocumentFieldType,
)
from campaignflow.documents.exceptions import DocumentStructureConflict
from campaignflow.documents.generators import DocumentGenerator
from campaignflow.documents.rich_text import RichTextContent
from campaignflow.documents.validators import (
    DocumentTemplateValidator,
    validate_document_content,
)


class DocumentEditorConfig:

    @staticmethod
    def get_config():
        return {
            "schema_version": 1,
            "node_types": sorted(RICH_TEXT_NODE_TYPES),
            "mark_types": sorted(RICH_TEXT_MARK_TYPES),
            "heading_levels": sorted(RICH_TEXT_HEADING_LEVELS),
            "text_alignments": sorted(RICH_TEXT_ALIGNMENTS),
            "url_schemes": sorted(RICH_TEXT_URL_SCHEMES),
            "section_types": [
                {"value": value, "label": label}
                for value, label in DocumentSectionType.choices
            ],
            "field_types": [
                {"value": value, "label": label}
                for value, label in DocumentFieldType.choices
            ],
            "limits": {
                "max_rich_text_bytes": MAX_RICH_TEXT_BYTES,
                "max_rich_text_nodes": MAX_RICH_TEXT_NODES,
                "max_rich_text_depth": MAX_RICH_TEXT_DEPTH,
                "max_rich_text_length": MAX_RICH_TEXT_LENGTH,
                "max_document_bytes": MAX_DOCUMENT_CONTENT_BYTES,
                "max_sections": MAX_TEMPLATE_SECTIONS,
            },
        }


class DocumentEditor:

    NON_EDITABLE_SECTION_TYPES = {
        DocumentSectionType.HEADING,
        DocumentSectionType.TABLE,
    }

    def __init__(self, *, document):
        self.document = document
        self.structure = deepcopy(document.structure_snapshot)
        self.content = deepcopy(document.content)

    def get_definition(self, *, section_id):
        for section in self.structure["sections"]:
            if section["id"] == section_id:
                return section

        raise NotFound("Document section not found.")

    def get_section_value(self, *, section_id):
        self.get_definition(section_id=section_id)

        return self.content["sections"][section_id]

    def validate(self):
        try:
            DocumentTemplateValidator.validate(self.structure)

            validate_document_content(
                structure=self.structure,
                content=self.content,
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

    def initialize_section(self, *, definition):
        generator = DocumentGenerator(
            campaign=self.document.campaign,
            populate_placeholders=False,
        )

        return generator.generate_section(section=definition)

    @staticmethod
    def normalize_value(*, value, field_type):
        if field_type == DocumentFieldType.RICH_TEXT:
            try:
                return RichTextContent.normalize(value)
            except DjangoValidationError as exc:
                raise ValidationError(exc.messages) from exc

        return deepcopy(value)

    def update_key_value_section(self, *, definition, value):
        if not isinstance(value, dict):
            raise ValidationError("Expected an object of field values.")

        section_id = definition["id"]

        current = deepcopy(
            self.content["sections"][section_id],
        )

        fields = {
            field["id"]: field
            for field in definition["fields"]
        }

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

            current[field_id] = self.normalize_value(
                value=new_value,
                field_type=field["type"],
            )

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

        current.update(deepcopy(value))

        return current

    def update_section(self, *, section_id, value):
        definition = self.get_definition(section_id=section_id)
        section_type = definition["type"]

        if section_type in self.NON_EDITABLE_SECTION_TYPES:
            raise ValidationError({
                section_id: "This section cannot be edited through this endpoint.",
            })

        if section_type == DocumentSectionType.KEY_VALUE:
            value = self.update_key_value_section(
                definition=definition,
                value=value,
            )

        elif section_type == DocumentSectionType.CHECKLIST:
            value = self.update_checklist(
                definition=definition,
                value=value,
            )

        elif section_type in SECTION_FIELD_TYPES:
            value = self.normalize_value(
                value=value,
                field_type=SECTION_FIELD_TYPES[section_type],
            )

        self.content["sections"][section_id] = deepcopy(value)

    def update_sections(self, *, sections):
        if not isinstance(sections, dict) or not sections:
            raise ValidationError({
                "sections": "At least one section is required.",
            })

        for section_id, value in sections.items():
            self.update_section(
                section_id=section_id,
                value=value,
            )

        self.validate()

    def add_section(self, *, definition, position=None):
        definition = deepcopy(definition)

        self.validate_definition(definition=definition)

        section_id = definition["id"]

        if definition["type"] == DocumentSectionType.TABLE:
            raise ValidationError(
                "Table structure management is not supported by this endpoint.",
            )

        if section_id in self.content["sections"]:
            raise ValidationError({
                "id": "Section identifier already exists.",
            })

        sections = self.structure["sections"]

        if position is None:
            position = len(sections)

        if type(position) is not int or not 0 <= position <= len(sections):
            raise ValidationError({
                "position": "Invalid section position.",
            })

        sections.insert(position, definition)

        self.content["sections"][section_id] = self.initialize_section(
            definition=definition,
        )

        self.validate()

    def remove_section(self, *, section_id, confirm=False):
        definition = self.get_definition(section_id=section_id)

        if definition["type"] == DocumentSectionType.TABLE:
            raise ValidationError(
                "Table removal is not supported by this endpoint.",
            )

        if not confirm:
            raise DocumentStructureConflict(
                section_id=section_id,
                message="Section removal requires explicit confirmation.",
            )

        self.structure["sections"] = [
            section
            for section in self.structure["sections"]
            if section["id"] != section_id
        ]

        del self.content["sections"][section_id]

        self.validate()

    def reorder_sections(self, *, section_ids):
        definitions = {
            section["id"]: section
            for section in self.structure["sections"]
        }

        if len(section_ids) != len(set(section_ids)):
            raise ValidationError({
                "section_ids": "Duplicate section identifiers.",
            })

        if set(section_ids) != set(definitions):
            raise ValidationError({
                "section_ids": "All document sections must be included.",
            })

        self.structure["sections"] = [
            definitions[section_id]
            for section_id in section_ids
        ]

        self.validate()

    @staticmethod
    def get_field_type(definition):
        return SECTION_FIELD_TYPES.get(definition["type"])

    def convert_section_value(self, *, original, replacement, value):
        old_type = self.get_field_type(original)
        new_type = self.get_field_type(replacement)

        if old_type not in DOCUMENT_TEXT_FIELD_TYPES:
            return None, False

        if new_type not in DOCUMENT_TEXT_FIELD_TYPES:
            return None, False

        if new_type == DocumentFieldType.RICH_TEXT:
            return self.normalize_value(
                value=value,
                field_type=new_type,
            ), True

        if old_type == DocumentFieldType.RICH_TEXT:
            # Conversion to plain text discards formatting.
            return None, False

        return deepcopy(value), True

    def preserve_key_value_fields(self, *, original, replacement, value, confirm):
        old_fields = {
            field["id"]: field
            for field in original["fields"]
        }

        new_fields = {
            field["id"]: field
            for field in replacement["fields"]
        }

        result = self.initialize_section(definition=replacement)

        for field_id, old_field in old_fields.items():
            new_field = new_fields.get(field_id)

            if not old_field.get("editable", True):
                if new_field != old_field:
                    raise PermissionDenied(
                        f"Read-only field '{field_id}' cannot be modified.",
                    )

            if new_field is None:
                if not confirm:
                    raise DocumentStructureConflict(
                        section_id=original["id"],
                        message=f"Removing field '{field_id}' requires confirmation.",
                    )

                continue

            old_value = value[field_id]

            try:
                DocumentTemplateValidator.validate_default(
                    old_value,
                    new_field["type"],
                    f"fields.{field_id}",
                    new_field.get("options"),
                )

                result[field_id] = deepcopy(old_value)

            except DjangoValidationError:
                if not confirm:
                    raise DocumentStructureConflict(
                        section_id=original["id"],
                        message=f"Changing field '{field_id}' would discard its value.",
                    )

        return result

    def update_definition(self, *, section_id, definition, confirm=False):
        original = self.get_definition(section_id=section_id)
        replacement = deepcopy(definition)

        if replacement.get("id") != section_id:
            raise ValidationError({
                "id": "Section identifier cannot be changed.",
            })

        self.validate_definition(definition=replacement)

        if DocumentSectionType.TABLE in {
            original["type"], replacement["type"],
        }:
            raise ValidationError(
                "Table definitions must be managed through the table API.",
            )

        old_value = self.get_section_value(section_id=section_id)

        if original["type"] == DocumentSectionType.KEY_VALUE:
            if replacement["type"] != DocumentSectionType.KEY_VALUE:
                if any(
                    not field.get("editable", True)
                    for field in original["fields"]
                ):
                    raise PermissionDenied(
                        "Section contains read-only fields.",
                    )

        if original["type"] == replacement["type"]:
            if original["type"] == DocumentSectionType.KEY_VALUE:
                new_value = self.preserve_key_value_fields(
                    original=original,
                    replacement=replacement,
                    value=old_value,
                    confirm=confirm,
                )

            elif original["type"] == DocumentSectionType.CHECKLIST:
                new_items = set(replacement["items"])
                removed = set(old_value) - new_items

                if removed and not confirm:
                    raise DocumentStructureConflict(
                        section_id=section_id,
                        message="Removing checklist items requires confirmation.",
                    )

                new_value = {
                    item: old_value.get(item, False)
                    for item in replacement["items"]
                }

            else:
                new_value = deepcopy(old_value)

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

        index = next(
            index for index, section in enumerate(self.structure["sections"])
            if section["id"] == section_id
        )

        self.structure["sections"][index] = replacement
        self.content["sections"][section_id] = new_value

        try:
            self.validate()

        except ValidationError:
            if not confirm or replacement["type"] == DocumentSectionType.KEY_VALUE:
                raise

            self.content["sections"][section_id] = self.initialize_section(
                definition=replacement,
            )

            self.validate()