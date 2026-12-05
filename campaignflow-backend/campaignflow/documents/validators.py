import json
import re

from datetime import date
from decimal import Decimal, DecimalException
from uuid import UUID

from django.core.exceptions import ValidationError
from django.core.validators import URLValidator
from django.utils.dateparse import parse_datetime

from campaignflow.documents import constants as C
from campaignflow.documents.constants import (
    MAX_TEMPLATE_SECTIONS, MAX_TABLE_COLUMNS, MAX_SECTION_FIELDS,
    MAX_SELECTION_OPTIONS, MAX_TEMPLATE_STRUCTURE_BYTES,
    TEMPLATE_SCHEMA_VERSION, SECTION_FIELD_TYPES,
    MAX_DOCUMENT_CONTENT_BYTES, MAX_TABLE_ROW_BYTES,
    MAX_DOCUMENT_TABLE_ROWS, MAX_DOCUMENT_TOTAL_ROWS,
    TABLE_MAX_ABSOLUTE_VALUE, TABLE_DECIMAL_PLACES,
    TABLE_COLUMN_EXTRA_KEYS, TABLE_FORMATS, TABLE_SUPPORTED_CURRENCIES,
    TABLE_NUMERIC_FIELD_TYPES, TABLE_MIN_COLUMN_WIDTH,
    TABLE_MAX_COLUMN_WIDTH, TABLE_MAX_PAGE_SIZE,
    MAX_TABLE_FILTERS, MAX_TABLE_SORT_FIELDS,
    MAX_TABLE_BULK_ROWS, MAX_TABLE_BULK_CELLS,
    MAX_TABLE_MUTATION_BYTES,
)
from campaignflow.documents.enums import (
    DocumentSectionType, DocumentFieldType, DocumentStatus, DocumentTemplateCategory,
    DocumentVersionEntityType, DocumentVersionChangeType,
    TableAggregationType, TableFilterOperator, TableReferenceType,
)
from campaignflow.documents.placeholders import DocumentPlaceholderRegistry
from campaignflow.documents.rich_text import RichTextContent


def validate_json_size(value, max_bytes, path):
    try:
        encoded = json.dumps(
            value, ensure_ascii=False, allow_nan=False,
            separators=(",", ":"),
        ).encode("utf-8")

    except (TypeError, ValueError, UnicodeError, RecursionError) as exc:
        raise ValidationError(f"{path}: Invalid JSON value.") from exc

    if len(encoded) > max_bytes:
        raise ValidationError(f"{path}: Maximum allowed size exceeded.")

    return len(encoded)


class DocumentTemplateValidator:
    IDENTIFIER_PATTERN = re.compile(r"^[a-z][a-z0-9_-]{0,99}$")

    FIELD_KEYS = {
        "id", "label", "type", "required", "editable",
        "default", "options", "placeholder", "description",
    }

    SECTION_KEYS = {
        "id", "title", "type", "description", "instructions",
        "required", "default", "placeholder",
        "columns", "fields", "options", "items",
    }

    @staticmethod
    def fail(path, message):
        raise ValidationError(f"{path}: {message}")

    @classmethod
    def validate_identifier(cls, value, path):
        if not isinstance(value, str) or not cls.IDENTIFIER_PATTERN.fullmatch(value):
            cls.fail(path, "Invalid identifier.")

    @classmethod
    def validate_string(cls, value, path, max_length=10000, allow_blank=False):
        if not isinstance(value, str):
            cls.fail(path, "Expected a string.")

        if not allow_blank and not value.strip():
            cls.fail(path, "This field cannot be blank.")

        if len(value) > max_length:
            cls.fail(path, f"Maximum length is {max_length}.")

    @classmethod
    def validate_boolean(cls, value, path):
        if type(value) is not bool:
            cls.fail(path, "Expected a boolean.")

    @classmethod
    def validate_keys(cls, value, allowed_keys, path):
        if not isinstance(value, dict):
            cls.fail(path, "Expected an object.")

        if any(not isinstance(key, str) for key in value):
            cls.fail(path, "Object keys must be strings.")

        unknown = set(value) - set(allowed_keys)

        if unknown:
            cls.fail(path, f"Unknown fields: {', '.join(sorted(unknown))}.")

    @classmethod
    def validate_options(cls, options, path):
        if not isinstance(options, list) or not options:
            cls.fail(path, "A non-empty list of options is required.")

        if len(options) > MAX_SELECTION_OPTIONS:
            cls.fail(path, f"Maximum {MAX_SELECTION_OPTIONS} options are allowed.")

        for index, option in enumerate(options):
            cls.validate_string(option, f"{path}[{index}]", max_length=255)

        if len(options) != len(set(options)):
            cls.fail(path, "Duplicate options are not allowed.")

    @classmethod
    def validate_numeric(cls, value, path, field_type):
        if field_type == DocumentFieldType.INTEGER:
            if type(value) is not int or abs(value) > TABLE_MAX_ABSOLUTE_VALUE:
                cls.fail(path, "Expected an integer within the supported range.")

            return

        if type(value) not in {int, float, str}:
            cls.fail(path, "Expected a numeric value.")

        if isinstance(value, str) and len(value) > 64:
            cls.fail(path, "Numeric value is too long.")

        try:
            number = Decimal(str(value))

            if not number.is_finite():
                cls.fail(path, "Numeric value must be finite.")

            if number.copy_abs() > TABLE_MAX_ABSOLUTE_VALUE:
                cls.fail(path, "Numeric value is outside the supported range.")

            if number.as_tuple().exponent < -TABLE_DECIMAL_PLACES:
                cls.fail(path, f"Maximum {TABLE_DECIMAL_PLACES} decimal places are allowed.")

            if field_type == DocumentFieldType.PERCENTAGE and not 0 <= number <= 100:
                cls.fail(path, "Percentage must be between 0 and 100.")

        except DecimalException as exc:
            raise ValidationError(f"{path}: Invalid numeric value.") from exc

    @classmethod
    def validate_default(cls, value, field_type, path, options=None):
        if field_type not in DocumentFieldType.values:
            cls.fail(path, "Unsupported field type.")

        if value is None:
            return

        if field_type == DocumentFieldType.RICH_TEXT:
            try:
                RichTextContent.normalize(value)
            except ValidationError as exc:
                cls.fail(path, "; ".join(exc.messages))

        elif field_type in {
            DocumentFieldType.TEXT,
            DocumentFieldType.LONG_TEXT,
        }:
            cls.validate_string(value, path, allow_blank=True)

        elif field_type in TABLE_NUMERIC_FIELD_TYPES:
            cls.validate_numeric(value, path, field_type)

        elif field_type == DocumentFieldType.BOOLEAN:
            cls.validate_boolean(value, path)

        elif field_type == DocumentFieldType.DATE:
            try:
                if not isinstance(value, str):
                    raise ValueError

                parsed = date.fromisoformat(value)

                if parsed.isoformat() != value:
                    raise ValueError

            except (TypeError, ValueError):
                cls.fail(path, "Expected an ISO date in YYYY-MM-DD format.")

        elif field_type == DocumentFieldType.DATETIME:
            try:
                parsed = parse_datetime(value) if isinstance(value, str) else None

                if parsed is None or parsed.utcoffset() is None:
                    raise ValueError

            except (ValueError, TypeError, OverflowError):
                cls.fail(path, "Expected a timezone-aware ISO datetime.")

        elif field_type == DocumentFieldType.URL:
            if not isinstance(value, str):
                cls.fail(path, "Expected a URL string.")

            try:
                URLValidator(schemes=["http", "https"])(value)
            except (ValidationError, TypeError, ValueError):
                cls.fail(path, "Expected a valid HTTP or HTTPS URL.")

        elif field_type == DocumentFieldType.CHOICE:
            if not isinstance(value, str) or value not in (options or []):
                cls.fail(path, "Value must be one of the available options.")

        elif field_type == DocumentFieldType.MULTI_SELECT:
            if not isinstance(value, list):
                cls.fail(path, "Expected a list of selected options.")

            if any(
                not isinstance(item, str) or item not in (options or [])
                for item in value
            ):
                cls.fail(path, "Invalid selected options.")

            if len(value) != len(set(value)):
                cls.fail(path, "Duplicate selections are not allowed.")

        elif field_type == DocumentFieldType.REFERENCE:
            try:
                if not isinstance(value, str):
                    raise ValueError

                UUID(value)

            except (ValueError, TypeError, AttributeError):
                cls.fail(path, "Expected a UUID string.")

    @classmethod
    def validate_placeholder(cls, placeholder, path, expected_type):
        if not isinstance(placeholder, str):
            cls.fail(path, "Placeholder must be a string.")

        definition = DocumentPlaceholderRegistry.get(key=placeholder)

        if definition is None:
            cls.fail(path, "Unsupported placeholder.")

        actual_type = definition["data_type"]

        compatible_types = {
            "text": {"text"},
            "long_text": {"text", "long_text"},
            "rich_text": {"text", "long_text"},
            "date": {"date"},
            "collection": {"collection"},
        }

        if actual_type not in compatible_types.get(expected_type, {expected_type}):
            cls.fail(path, "Placeholder is incompatible with the field type.")

    @classmethod
    def validate_field(cls, field, path, is_column=False):
        allowed_keys = cls.FIELD_KEYS

        if is_column:
            allowed_keys = allowed_keys | TABLE_COLUMN_EXTRA_KEYS

        cls.validate_keys(field, allowed_keys, path)
        cls.validate_identifier(field.get("id"), f"{path}.id")
        cls.validate_string(field.get("label"), f"{path}.label", max_length=255)

        field_type = field.get("type")

        if field_type not in DocumentFieldType.values:
            cls.fail(f"{path}.type", "Unsupported field type.")

        for key in ("required", "editable"):
            if key in field:
                cls.validate_boolean(field[key], f"{path}.{key}")

        if "description" in field:
            cls.validate_string(
                field["description"], f"{path}.description", allow_blank=True,
            )

        if field_type in {
            DocumentFieldType.CHOICE,
            DocumentFieldType.MULTI_SELECT,
        }:
            cls.validate_options(field.get("options"), f"{path}.options")

        elif "options" in field:
            cls.fail(f"{path}.options", "Options are only supported for selection fields.")

        if field_type == DocumentFieldType.CALCULATED:
            if not is_column:
                cls.fail(path, "Calculated fields are only supported in tables.")

            if field.get("editable", True):
                cls.fail(f"{path}.editable", "Calculated columns must be read-only.")

            if "default" in field or "placeholder" in field:
                cls.fail(path, "Calculated columns cannot have defaults or placeholders.")

        if "placeholder" in field:
            cls.validate_placeholder(
                field["placeholder"], f"{path}.placeholder", field_type,
            )

        if "default" in field:
            cls.validate_default(
                field["default"], field_type,
                f"{path}.default", field.get("options"),
            )

        if is_column:
            cls.validate_column_metadata(field, path)

    @classmethod
    def validate_column_metadata(cls, column, path):
        field_type = column["type"]

        if "width" in column:
            width = column["width"]

            if type(width) is not int or not TABLE_MIN_COLUMN_WIDTH <= width <= TABLE_MAX_COLUMN_WIDTH:
                cls.fail(
                    f"{path}.width",
                    f"Width must be between {TABLE_MIN_COLUMN_WIDTH} and {TABLE_MAX_COLUMN_WIDTH}.",
                )

        if "format" in column:
            value = column["format"]

            if not isinstance(value, str) or value not in TABLE_FORMATS:
                cls.fail(f"{path}.format", "Unsupported column format.")

        if "reference_type" in column:
            if field_type != DocumentFieldType.REFERENCE:
                cls.fail(path, "Reference type is only supported for reference columns.")

            if column["reference_type"] not in TableReferenceType.values:
                cls.fail(f"{path}.reference_type", "Unsupported reference type.")

        elif field_type == DocumentFieldType.REFERENCE:
            cls.fail(f"{path}.reference_type", "Reference type is required.")

        if "currency" in column:
            currency = column["currency"]

            if field_type not in {
                DocumentFieldType.CURRENCY,
                DocumentFieldType.CALCULATED,
            }:
                cls.fail(path, "Currency metadata is not supported for this column type.")

            if not isinstance(currency, str) or currency not in TABLE_SUPPORTED_CURRENCIES:
                cls.fail(f"{path}.currency", "Unsupported currency.")

        if "currency_column" in column:
            if field_type != DocumentFieldType.CURRENCY:
                cls.fail(path, "Currency column is only supported for currency fields.")

            cls.validate_identifier(
                column["currency_column"], f"{path}.currency_column",
            )

            if "currency" in column:
                cls.fail(path, "Fixed currency and currency column cannot be combined.")

        if "formula" in column:
            if field_type != DocumentFieldType.CALCULATED:
                cls.fail(path, "Formulas are only supported for calculated columns.")

            if not isinstance(column["formula"], dict):
                cls.fail(f"{path}.formula", "Formula must be an object.")

        if "aggregation" in column:
            aggregation = column["aggregation"]

            if aggregation not in TableAggregationType.values:
                cls.fail(f"{path}.aggregation", "Unsupported aggregation.")

            if aggregation in {
                TableAggregationType.SUM,
                TableAggregationType.AVG,
                TableAggregationType.MIN,
                TableAggregationType.MAX,
            } and field_type not in TABLE_NUMERIC_FIELD_TYPES:
                cls.fail(path, "Numeric aggregation requires a numeric column.")

    @classmethod
    def validate_fields(cls, fields, path, max_items, is_column=False):
        if not isinstance(fields, list) or not fields:
            cls.fail(path, "A non-empty list of fields is required.")

        if len(fields) > max_items:
            cls.fail(path, f"Maximum {max_items} fields are allowed.")

        identifiers = set()

        for index, field in enumerate(fields):
            field_path = f"{path}[{index}]"

            cls.validate_field(field, field_path, is_column=is_column)

            if field["id"] in identifiers:
                cls.fail(field_path, "Duplicate field identifier.")

            identifiers.add(field["id"])

    @classmethod
    def validate_section(cls, section, path):
        cls.validate_keys(section, cls.SECTION_KEYS, path)
        cls.validate_identifier(section.get("id"), f"{path}.id")
        cls.validate_string(section.get("title"), f"{path}.title", max_length=255)

        section_type = section.get("type")

        if section_type not in DocumentSectionType.values:
            cls.fail(f"{path}.type", "Unsupported section type.")

        for key in ("description", "instructions"):
            if key in section:
                cls.validate_string(section[key], f"{path}.{key}", allow_blank=True)

        if "required" in section:
            cls.validate_boolean(section["required"], f"{path}.required")

        configuration_fields = {
            DocumentSectionType.TABLE: {"columns", "placeholder"},
            DocumentSectionType.KEY_VALUE: {"fields"},
            DocumentSectionType.CHECKLIST: {"items"},
            DocumentSectionType.SELECT: {"options", "default"},
            DocumentSectionType.MULTI_SELECT: {"options", "default"},
            DocumentSectionType.HEADING: set(),
        }

        allowed_configuration = configuration_fields.get(
            section_type, {"default", "placeholder"},
        )

        provided_configuration = set(section) & {
            "columns", "fields", "options", "items", "default", "placeholder",
        }

        if provided_configuration - allowed_configuration:
            cls.fail(path, "Invalid configuration for this section type.")

        if section_type == DocumentSectionType.TABLE:
            DocumentTableValidator.validate_columns(
                columns=section.get("columns"),
                path=f"{path}.columns",
                require_formulas=True,
            )

            if "placeholder" in section:
                cls.validate_placeholder(
                    section["placeholder"], f"{path}.placeholder", "collection",
                )

        elif section_type == DocumentSectionType.KEY_VALUE:
            cls.validate_fields(
                section.get("fields"), f"{path}.fields", MAX_SECTION_FIELDS,
            )

        elif section_type == DocumentSectionType.CHECKLIST:
            cls.validate_options(section.get("items"), f"{path}.items")

        elif section_type in {
            DocumentSectionType.SELECT,
            DocumentSectionType.MULTI_SELECT,
        }:
            cls.validate_options(section.get("options"), f"{path}.options")

            field_type = (
                DocumentFieldType.CHOICE
                if section_type == DocumentSectionType.SELECT
                else DocumentFieldType.MULTI_SELECT
            )

            default = section.get(
                "default",
                [] if field_type == DocumentFieldType.MULTI_SELECT else None,
            )

            if field_type == DocumentFieldType.MULTI_SELECT and default is None:
                cls.fail(f"{path}.default", "Expected a list.")

            cls.validate_default(
                default, field_type, f"{path}.default", section["options"],
            )

        elif section_type in SECTION_FIELD_TYPES:
            field_type = SECTION_FIELD_TYPES[section_type]

            if "default" in section:
                cls.validate_default(
                    section["default"], field_type, f"{path}.default",
                )

            if "placeholder" in section:
                cls.validate_placeholder(
                    section["placeholder"], f"{path}.placeholder", field_type,
                )

    @classmethod
    def validate(cls, structure, require_sections=False):
        validate_json_size(
            structure, MAX_TEMPLATE_STRUCTURE_BYTES, "structure",
        )

        cls.validate_keys(structure, {"schema_version", "sections"}, "structure")

        if (
            type(structure.get("schema_version")) is not int
            or structure["schema_version"] != TEMPLATE_SCHEMA_VERSION
        ):
            cls.fail("structure.schema_version", "Unsupported schema version.")

        sections = structure.get("sections")

        if not isinstance(sections, list):
            cls.fail("structure.sections", "Expected a list of sections.")

        if require_sections and not sections:
            cls.fail("structure.sections", "At least one section is required for publication.")

        if len(sections) > MAX_TEMPLATE_SECTIONS:
            cls.fail(
                "structure.sections",
                f"Maximum {MAX_TEMPLATE_SECTIONS} sections are allowed.",
            )

        identifiers = set()

        for index, section in enumerate(sections):
            path = f"structure.sections[{index}]"

            cls.validate_section(section, path)

            if section["id"] in identifiers:
                cls.fail(path, "Duplicate section identifier.")

            identifiers.add(section["id"])

        return structure


def validate_template_structure(value):
    DocumentTemplateValidator.validate(value)


def validate_document_period(*, period_start, period_end):
    if (period_start is None) != (period_end is None):
        raise ValidationError("Both reporting period dates are required.")

    if period_start is None:
        return

    if type(period_start) is not date or type(period_end) is not date:
        raise ValidationError("Reporting period must contain valid dates.")

    if period_start > period_end:
        raise ValidationError("End date cannot be before start date.")

    if period_end == date.max:
        raise ValidationError("End date exceeds the supported date range.")


def validate_document_content(*, structure, content):
    validator = DocumentTemplateValidator

    validator.validate(structure)

    validate_json_size(
        content, MAX_DOCUMENT_CONTENT_BYTES, "content",
    )

    validator.validate_keys(
        content, {"schema_version", "sections"}, "content",
    )

    if (
        type(content.get("schema_version")) is not int
        or content["schema_version"] != structure["schema_version"]
    ):
        raise ValidationError("Document schema version does not match its structure.")

    sections = content.get("sections")

    if not isinstance(sections, dict):
        raise ValidationError("Document sections must be an object.")

    definitions = {
        section["id"]: section for section in structure["sections"]
    }

    if set(sections) != set(definitions):
        raise ValidationError("Document sections do not match the template structure.")

    for section_id, definition in definitions.items():
        value = sections[section_id]
        section_type = definition["type"]
        path = f"content.sections.{section_id}"

        if section_type == DocumentSectionType.TABLE:
            if value is not None:
                validator.fail(path, "Table rows must be stored separately; expected null.")

        elif section_type == DocumentSectionType.KEY_VALUE:
            fields = {
                field["id"]: field for field in definition["fields"]
            }

            if not isinstance(value, dict) or set(value) != set(fields):
                validator.fail(path, "Invalid section fields.")

            for field_id, field in fields.items():
                validator.validate_default(
                    value[field_id], field["type"],
                    f"{path}.{field_id}", field.get("options"),
                )

        elif section_type == DocumentSectionType.CHECKLIST:
            if not isinstance(value, dict):
                validator.fail(path, "Expected a checklist object.")

            if set(value) != set(definition["items"]):
                validator.fail(path, "Checklist items do not match the structure.")

            for item, checked in value.items():
                validator.validate_boolean(checked, f"{path}.{item}")

        elif section_type == DocumentSectionType.SELECT:
            validator.validate_default(
                value, DocumentFieldType.CHOICE, path, definition["options"],
            )

        elif section_type == DocumentSectionType.MULTI_SELECT:
            if value is None:
                validator.fail(path, "Expected a list of selected options.")

            validator.validate_default(
                value, DocumentFieldType.MULTI_SELECT,
                path, definition["options"],
            )

        elif section_type == DocumentSectionType.HEADING:
            if value is not None:
                validator.fail(path, "Heading sections cannot contain values.")

        elif section_type in SECTION_FIELD_TYPES:
            validator.validate_default(
                value, SECTION_FIELD_TYPES[section_type], path,
            )

        else:
            validator.fail(path, "Unsupported document section type.")


class DocumentTableValidator:
    TEXT_FILTER_TYPES = {
        DocumentFieldType.TEXT,
        DocumentFieldType.LONG_TEXT,
        DocumentFieldType.URL,
        DocumentFieldType.CHOICE,
    }

    COMPARABLE_FIELD_TYPES = TABLE_NUMERIC_FIELD_TYPES | {
        DocumentFieldType.DATE,
        DocumentFieldType.DATETIME,
    }

    SORTABLE_FIELD_TYPES = COMPARABLE_FIELD_TYPES | {
        DocumentFieldType.TEXT,
        DocumentFieldType.LONG_TEXT,
        DocumentFieldType.URL,
        DocumentFieldType.CHOICE,
        DocumentFieldType.BOOLEAN,
        DocumentFieldType.REFERENCE,
    }

    @staticmethod
    def get_definitions(columns):
        return {column["id"]: column for column in columns}

    @classmethod
    def validate_columns(
        cls, *, columns, settings=None,
        path="columns", require_formulas=True,
    ):
        validator = DocumentTemplateValidator

        validator.validate_fields(
            columns, path, MAX_TABLE_COLUMNS, is_column=True,
        )

        definitions = cls.get_definitions(columns)

        for column in columns:
            currency_column_id = column.get("currency_column")

            if currency_column_id is None:
                continue

            currency_column = definitions.get(currency_column_id)

            if currency_column is None:
                validator.fail(path, "Referenced currency column does not exist.")

            if currency_column["type"] != DocumentFieldType.CHOICE:
                validator.fail(path, "Currency column must be a choice field.")

            if not set(currency_column["options"]).issubset(TABLE_SUPPORTED_CURRENCIES):
                validator.fail(path, "Currency column contains unsupported currencies.")

        if settings is not None and not isinstance(settings, dict):
            validator.fail("settings", "Expected an object.")

        formulas = cls.get_formulas(columns=columns, settings=settings)

        if require_formulas or formulas:
            from campaignflow.documents.formulas import TableFormulaEngine

            TableFormulaEngine(columns=columns, formulas=formulas)

        return columns

    @staticmethod
    def get_formulas(*, columns, settings=None):
        formulas = {
            column["id"]: column["formula"]
            for column in columns
            if "formula" in column
        }

        stored_formulas = (settings or {}).get("formulas", {})

        if not isinstance(stored_formulas, dict):
            raise ValidationError("Table formulas must be an object.")

        for column_id, formula in stored_formulas.items():
            if column_id in formulas and formulas[column_id] != formula:
                raise ValidationError(
                    f"Conflicting formula definitions for column '{column_id}'.",
                )

            formulas[column_id] = formula

        return formulas

    @classmethod
    def validate_row(cls, *, columns, values, path="row.values"):
        validator = DocumentTemplateValidator
        definitions = cls.get_definitions(columns)

        validator.validate_keys(values, definitions, path)
        validate_json_size(values, MAX_TABLE_ROW_BYTES, path)

        for column_id, value in values.items():
            column = definitions[column_id]

            validator.validate_default(
                value, column["type"],
                f"{path}.{column_id}", column.get("options"),
            )

        return values

    @classmethod
    def validate_writable_values(cls, *, columns, values, path="values"):
        validator = DocumentTemplateValidator
        definitions = cls.get_definitions(columns)

        validator.validate_keys(values, definitions, path)

        for column_id in values:
            column = definitions[column_id]

            if (
                not column.get("editable", True)
                or column["type"] == DocumentFieldType.CALCULATED
            ):
                validator.fail(
                    f"{path}.{column_id}",
                    "Column is read-only.",
                )

        return cls.validate_row(columns=columns, values=values, path=path)

    @classmethod
    def validate_bulk_values(cls, *, columns, rows):
        validator = DocumentTemplateValidator

        if not isinstance(rows, list) or not rows:
            validator.fail("rows", "A non-empty list of rows is required.")

        if len(rows) > MAX_TABLE_BULK_ROWS:
            validator.fail("rows", f"Maximum {MAX_TABLE_BULK_ROWS} rows are allowed.")

        validate_json_size(rows, MAX_TABLE_MUTATION_BYTES, "rows")

        total_cells = 0

        for index, values in enumerate(rows):
            cls.validate_writable_values(
                columns=columns, values=values, path=f"rows[{index}]",
            )

            total_cells += len(values)

            if total_cells > MAX_TABLE_BULK_CELLS:
                validator.fail("rows", "Bulk cell limit exceeded.")

        return rows

    @classmethod
    def validate_filters(cls, *, columns, filters):
        validator = DocumentTemplateValidator
        definitions = cls.get_definitions(columns)

        if not isinstance(filters, list):
            validator.fail("filters", "Expected a list.")

        if len(filters) > MAX_TABLE_FILTERS:
            validator.fail("filters", f"Maximum {MAX_TABLE_FILTERS} filters are allowed.")

        for index, item in enumerate(filters):
            path = f"filters[{index}]"

            validator.validate_keys(
                item, {"column_id", "operator", "value"}, path,
            )

            column_id = item.get("column_id")

            if not isinstance(column_id, str) or column_id not in definitions:
                validator.fail(path, "Unknown filter column.")

            column = definitions[column_id]
            field_type = column["type"]
            operator = item.get("operator")

            if operator not in TableFilterOperator.values:
                validator.fail(path, "Unsupported filter operator.")

            if operator in {
                TableFilterOperator.IS_EMPTY,
                TableFilterOperator.IS_NOT_EMPTY,
            }:
                if "value" in item:
                    validator.fail(path, "This operator does not accept a value.")

                continue

            if "value" not in item or item["value"] is None:
                validator.fail(path, "Filter value is required.")

            value = item["value"]

            if operator in {
                TableFilterOperator.CONTAINS,
                TableFilterOperator.STARTS_WITH,
                TableFilterOperator.ENDS_WITH,
            }:
                if field_type not in cls.TEXT_FILTER_TYPES:
                    validator.fail(path, "Text operator requires a text column.")

                validator.validate_string(value, f"{path}.value")

            elif operator in {
                TableFilterOperator.GT,
                TableFilterOperator.GTE,
                TableFilterOperator.LT,
                TableFilterOperator.LTE,
                TableFilterOperator.BETWEEN,
            }:
                if field_type not in cls.COMPARABLE_FIELD_TYPES:
                    validator.fail(path, "Range operator requires a comparable column.")

                if operator == TableFilterOperator.BETWEEN:
                    if not isinstance(value, list) or len(value) != 2:
                        validator.fail(path, "Between requires two values.")

                    for bound in value:
                        if bound is None:
                            validator.fail(path, "Range bounds cannot be null.")

                        validator.validate_default(bound, field_type, path)

                    if field_type in TABLE_NUMERIC_FIELD_TYPES:
                        lower, upper = map(lambda item: Decimal(str(item)), value)

                    elif field_type == DocumentFieldType.DATETIME:
                        lower, upper = map(parse_datetime, value)

                    else:
                        lower, upper = map(date.fromisoformat, value)

                    if lower > upper:
                        validator.fail(path, "Lower bound cannot exceed upper bound.")

                else:
                    validator.validate_default(value, field_type, path)

            elif operator == TableFilterOperator.IN:
                if field_type in {
                    DocumentFieldType.RICH_TEXT,
                    DocumentFieldType.MULTI_SELECT,
                }:
                    validator.fail(path, "This column type does not support the IN operator.")

                if not isinstance(value, list) or not value:
                    validator.fail(path, "Expected a non-empty list of values.")

                if len(value) > MAX_SELECTION_OPTIONS:
                    validator.fail(path, "Too many filter values.")

                for candidate in value:
                    if candidate is None:
                        validator.fail(path, "Filter values cannot be null.")

                    validator.validate_default(
                        candidate, field_type, path, column.get("options"),
                    )

            else:
                validator.validate_default(
                    value, field_type, path, column.get("options"),
                )

        return filters

    @classmethod
    def validate_sorting(cls, *, columns, sorting):
        validator = DocumentTemplateValidator
        definitions = cls.get_definitions(columns)

        if not isinstance(sorting, list):
            validator.fail("sorting", "Expected a list.")

        if len(sorting) > MAX_TABLE_SORT_FIELDS:
            validator.fail("sorting", "Too many sorting fields.")

        seen = set()

        for index, item in enumerate(sorting):
            path = f"sorting[{index}]"

            validator.validate_keys(item, {"column_id", "direction"}, path)

            column_id = item.get("column_id")

            if not isinstance(column_id, str) or column_id not in definitions:
                validator.fail(path, "Unknown sorting column.")

            if column_id in seen:
                validator.fail(path, "Duplicate sorting column.")

            if definitions[column_id]["type"] not in cls.SORTABLE_FIELD_TYPES:
                validator.fail(path, "Column type does not support sorting.")

            if item.get("direction") not in ("asc", "desc"):
                validator.fail(path, "Direction must be asc or desc.")

            seen.add(column_id)

        return sorting

    @classmethod
    def validate_preferences(cls, *, columns, preferences):
        validator = DocumentTemplateValidator
        column_ids = set(cls.get_definitions(columns))

        validator.validate_keys(
            preferences,
            {
                "visible_columns", "column_order", "column_widths",
                "sorting", "filters", "page_size",
            },
            "preferences",
        )

        for key in ("visible_columns", "column_order"):
            if key not in preferences:
                continue

            values = preferences[key]

            if not isinstance(values, list):
                validator.fail(key, "Expected a list.")

            if any(
                not isinstance(value, str) or value not in column_ids
                for value in values
            ):
                validator.fail(key, "Unknown column identifier.")

            if len(values) != len(set(values)):
                validator.fail(key, "Duplicate column identifier.")

            if key == "column_order" and set(values) != column_ids:
                validator.fail(key, "Column order must contain every column.")

        if "column_widths" in preferences:
            widths = preferences["column_widths"]

            validator.validate_keys(widths, column_ids, "column_widths")

            for column_id, width in widths.items():
                if type(width) is not int or not TABLE_MIN_COLUMN_WIDTH <= width <= TABLE_MAX_COLUMN_WIDTH:
                    validator.fail(
                        f"column_widths.{column_id}", "Invalid column width.",
                    )

        if "page_size" in preferences:
            page_size = preferences["page_size"]

            if type(page_size) is not int or not 1 <= page_size <= TABLE_MAX_PAGE_SIZE:
                validator.fail("page_size", "Invalid page size.")

        if "sorting" in preferences:
            cls.validate_sorting(
                columns=columns, sorting=preferences["sorting"],
            )

        if "filters" in preferences:
            cls.validate_filters(
                columns=columns, filters=preferences["filters"],
            )

        return preferences


class DocumentCompletionValidator:

    @staticmethod
    def is_empty(value, field_type=None):
        if value is None:
            return True

        if field_type == DocumentFieldType.RICH_TEXT:
            return RichTextContent.is_empty(value)

        if isinstance(value, str):
            return not value.strip()

        if isinstance(value, (list, dict)):
            return not value

        return False

    @staticmethod
    def get_missing_section(section_id, path, message):
        return {
            "section_id": section_id,
            "path": path,
            "message": message,
        }

    @staticmethod
    def get_missing_field(section_id, field_id, path, message, row_id=None):
        result = {
            "section_id": section_id,
            "field_id": field_id,
            "path": path,
            "message": message,
        }

        if row_id is not None:
            result["row_id"] = str(row_id)

        return result

    @classmethod
    def validate(cls, *, structure, content, tables=None):
        missing_sections = []
        missing_fields = []
        errors = []
        total_rows = 0

        try:
            validate_document_content(structure=structure, content=content)

        except ValidationError as exc:
            return {
                "is_valid": False,
                "is_complete": False,
                "missing_sections": [],
                "missing_fields": [],
                "errors": exc.messages,
            }

        values = content["sections"]

        for section in structure["sections"]:
            section_id = section["id"]
            section_type = section["type"]
            value = values[section_id]
            path = f"sections.{section_id}"

            if section_type == DocumentSectionType.HEADING:
                continue

            if section_type == DocumentSectionType.KEY_VALUE:
                for field in section["fields"]:
                    field_id = field["id"]

                    if field.get("required") and cls.is_empty(value[field_id], field["type"]):
                        missing_fields.append(
                            cls.get_missing_field(
                                section_id, field_id, f"{path}.{field_id}",
                                "Required field is empty.",
                            ),
                        )

                if section.get("required") and all(
                    cls.is_empty(value[field["id"]], field["type"])
                    for field in section["fields"]
                ):
                    missing_sections.append(
                        cls.get_missing_section(
                            section_id, path, "Required section is empty.",
                        ),
                    )

            elif section_type == DocumentSectionType.TABLE:
                if tables is None or section_id not in tables:
                    errors.append(f"{path}: Table data is required.")
                    continue

                table = tables[section_id]
                columns = table["columns"]
                rows = table["rows"]

                try:
                    DocumentTableValidator.validate_columns(
                        columns=columns,
                        settings=table.get("settings"),
                    )

                except ValidationError as exc:
                    errors.extend(exc.messages)
                    continue

                row_count = 0

                for row in rows:
                    row_count += 1
                    total_rows += 1

                    if row_count > MAX_DOCUMENT_TABLE_ROWS:
                        errors.append(f"{path}: Table row limit exceeded.")
                        break

                    if total_rows > MAX_DOCUMENT_TOTAL_ROWS:
                        errors.append("Document table row limit exceeded.")
                        break

                    row_id = str(row["id"])
                    row_values = row["values"]
                    row_path = f"{path}.{row_id}"

                    try:
                        DocumentTableValidator.validate_row(
                            columns=columns,
                            values=row_values,
                            path=row_path,
                        )

                    except ValidationError as exc:
                        errors.extend(exc.messages)
                        continue

                    for column in columns:
                        column_id = column["id"]

                        if column.get("required") and cls.is_empty(
                            row_values.get(column_id), column["type"],
                        ):
                            missing_fields.append(
                                cls.get_missing_field(
                                    section_id, column_id,
                                    f"{row_path}.{column_id}",
                                    "Required table cell is empty.",
                                    row_id=row_id,
                                ),
                            )

                if section.get("required") and row_count == 0:
                    missing_sections.append(
                        cls.get_missing_section(
                            section_id, path, "Required table has no rows.",
                        ),
                    )

            elif section_type == DocumentSectionType.CHECKLIST:
                if section.get("required"):
                    for item, checked in value.items():
                        if not checked:
                            missing_fields.append(
                                cls.get_missing_field(
                                    section_id, item, f"{path}.{item}",
                                    "Required checklist item is unchecked.",
                                ),
                            )

            elif section.get("required") and cls.is_empty(
                value, SECTION_FIELD_TYPES.get(section_type),
            ):
                missing_sections.append(
                    cls.get_missing_section(
                        section_id, path, "Required section is empty.",
                    ),
                )

        return {
            "is_valid": not errors,
            "is_complete": not missing_sections and not missing_fields and not errors,
            "missing_sections": missing_sections,
            "missing_fields": missing_fields,
            "errors": errors,
        }

class DocumentVersionValidator:
    """Validate history envelopes separately from current restoration rules."""

    @staticmethod
    def require_keys(value, keys, path):
        DocumentTemplateValidator.validate_keys(value, keys, path)
        if set(value) != set(keys):
            raise ValidationError(f"{path}: Missing required fields.")

    @staticmethod
    def validate_integer(value, path, minimum=0, maximum=2 ** 63 - 1):
        if type(value) is not int or not minimum <= value <= maximum:
            raise ValidationError(f"{path}: Invalid integer.")

    @staticmethod
    def validate_uuid(value, path):
        try:
            if not isinstance(value, str) or str(UUID(value)) != value:
                raise ValueError
        except (ValueError, TypeError, AttributeError) as exc:
            raise ValidationError(f"{path}: Expected a canonical UUID string.") from exc

    @classmethod
    def validate_metadata(cls, metadata):
        cls.require_keys(metadata, C.DOCUMENT_VERSION_METADATA_FIELDS, "metadata")
        validate_json_size(metadata, C.MAX_DOCUMENT_VERSION_METADATA_BYTES, "metadata")
        validator = DocumentTemplateValidator
        validator.validate_string(metadata["title"], "metadata.title", max_length=255)
        if not isinstance(metadata["description"], str):
            validator.fail("metadata.description", "Expected a string.")
        if metadata["category"] not in DocumentTemplateCategory.values:
            validator.fail("metadata.category", "Unsupported category.")
        if metadata["status"] not in DocumentStatus.values:
            validator.fail("metadata.status", "Unsupported status.")
        for field in C.DOCUMENT_VERSION_METADATA_REFERENCE_FIELDS:
            if metadata[field] is not None:
                cls.validate_uuid(metadata[field], f"metadata.{field}")
        dates = []
        for field in ("period_start", "period_end"):
            value = metadata[field]
            validator.validate_default(value, DocumentFieldType.DATE, f"metadata.{field}")
            dates.append(date.fromisoformat(value) if value is not None else None)
        validate_document_period(period_start=dates[0], period_end=dates[1])
        validator.validate_boolean(metadata["is_archived"], "metadata.is_archived")
        validator.validate_default(metadata["archived_at"], DocumentFieldType.DATETIME, "metadata.archived_at")
        if metadata["is_archived"] != (metadata["archived_at"] is not None):
            validator.fail("metadata.archived_at", "Inconsistent archive state.")
        return metadata

    @classmethod
    def validate_state(cls, state, *, for_restore=False):
        cls.require_keys(state, C.DOCUMENT_VERSION_STATE_KEYS, "state")
        if type(state["schema_version"]) is not int or state["schema_version"] not in C.DOCUMENT_HISTORY_SUPPORTED_SCHEMA_VERSIONS:
            raise ValidationError("Unsupported history schema version.")
        cls.validate_metadata(state["metadata"])
        validate_json_size(state["structure"], C.MAX_DOCUMENT_VERSION_STRUCTURE_BYTES, "structure")
        validate_json_size(state["content"], C.MAX_DOCUMENT_VERSION_CONTENT_BYTES, "content")
        validate_document_content(structure=state["structure"], content=state["content"])
        tables = state["tables"]
        if not isinstance(tables, dict) or len(tables) > C.MAX_DOCUMENT_VERSION_TABLES:
            raise ValidationError("Invalid historical table collection.")
        definitions = {section["id"]: section for section in state["structure"]["sections"] if section["type"] == DocumentSectionType.TABLE}
        table_ids, row_ids, section_ids = set(), set(), set()
        total_rows = 0
        completion_tables = {}
        for table_id, table in tables.items():
            cls.require_keys(table, C.DOCUMENT_VERSION_TABLE_STATE_KEYS, "table")
            cls.validate_uuid(table_id, "table.id")
            if table_id != table["id"] or table_id in table_ids:
                raise ValidationError("Inconsistent historical table identifier.")
            table_ids.add(table_id)
            section_id = table["section_id"]
            DocumentTemplateValidator.validate_identifier(section_id, "table.section_id")
            if section_id not in definitions or section_id in section_ids:
                raise ValidationError("Inconsistent historical table section.")
            section_ids.add(section_id)
            cls.validate_integer(table["schema_revision"], "table.schema_revision", minimum=1)
            for field in ("created_at", "updated_at"):
                DocumentTemplateValidator.validate_default(table[field], DocumentFieldType.DATETIME, f"table.{field}")
            if not isinstance(table["settings"], dict):
                raise ValidationError("Table settings must be an object.")
            validate_json_size({"columns": table["columns"], "settings": table["settings"]}, C.MAX_DOCUMENT_VERSION_TABLE_SCHEMA_BYTES, "table.schema")
            DocumentTableValidator.validate_columns(columns=table["columns"], settings=table["settings"])
            # Runtime formulas may be stored in settings rather than in columns.
            expected = definitions[section_id]["columns"]
            actual = table["columns"]
            if [{k: v for k, v in col.items() if k != "formula"} for col in expected] != [{k: v for k, v in col.items() if k != "formula"} for col in actual]:
                raise ValidationError("Historical table columns do not match document structure.")
            if DocumentTableValidator.get_formulas(columns=expected) != DocumentTableValidator.get_formulas(columns=actual, settings=table["settings"]):
                raise ValidationError("Historical formula definitions do not match document structure.")
            rows = table["rows"]
            if not isinstance(rows, dict) or len(rows) > C.MAX_DOCUMENT_VERSION_TABLE_ROWS:
                raise ValidationError("Invalid historical row collection.")
            total_rows += len(rows)
            if total_rows > C.MAX_DOCUMENT_VERSION_TOTAL_ROWS:
                raise ValidationError("Historical document row limit exceeded.")
            for row_id, row in rows.items():
                cls.require_keys(row, C.DOCUMENT_VERSION_ROW_STATE_KEYS, "row")
                cls.validate_uuid(row_id, "row.id")
                if row_id != row["id"] or row_id in row_ids:
                    raise ValidationError("Inconsistent historical row identifier.")
                row_ids.add(row_id)
                cls.validate_integer(row["position"], "row.position")
                cls.validate_integer(row["revision"], "row.revision", minimum=1)
                for field in ("created_at", "updated_at"):
                    DocumentTemplateValidator.validate_default(row[field], DocumentFieldType.DATETIME, f"row.{field}")
                DocumentTableValidator.validate_row(columns=actual, values=row["values"])
            if for_restore:
                completion_tables[section_id] = {"columns": actual, "settings": table["settings"], "rows": rows.values()}
        if section_ids != set(definitions):
            raise ValidationError("Historical table sections are incomplete.")
        if for_restore and state["metadata"]["status"] == DocumentStatus.COMPLETED:
            result = DocumentCompletionValidator.validate(structure=state["structure"], content=state["content"], tables=completion_tables)
            if not result["is_complete"]:
                raise ValidationError("The restored completed document must satisfy required fields.")
        return state

    @classmethod
    def validate_change(cls, change):
        cls.require_keys(change, C.DOCUMENT_VERSION_CHANGE_FIELDS, "change")
        cls.validate_integer(change["sequence"], "change.sequence", minimum=1)
        entity_type, operation = change["entity_type"], change["operation_type"]
        if entity_type not in DocumentVersionEntityType.values or operation not in DocumentVersionChangeType.values:
            raise ValidationError("Unsupported historical change type.")
        validator = DocumentTemplateValidator
        for field in ("entity_id", "parent_entity_id", "section_id", "column_id", "field_name"):
            validator.validate_string(change[field], f"change.{field}", max_length=C.MAX_DOCUMENT_VERSION_ENTITY_ID_LENGTH, allow_blank=field != "entity_id")
        for field in ("table_id", "row_id"):
            if change[field] is not None:
                cls.validate_uuid(change[field], f"change.{field}")
        if entity_type in C.DOCUMENT_VERSION_TABLE_ENTITY_TYPES and change["table_id"] is None:
            raise ValidationError("Historical table identifier is required.")
        if entity_type in C.DOCUMENT_VERSION_ROW_ENTITY_TYPES and change["row_id"] is None:
            raise ValidationError("Historical row identifier is required.")
        if entity_type in C.DOCUMENT_VERSION_COLUMN_ENTITY_TYPES and not change["column_id"]:
            raise ValidationError("Historical column identifier is required.")
        path = change["path"]
        if not isinstance(path, list) or not path or len(path) > C.MAX_DOCUMENT_VERSION_PATH_DEPTH:
            raise ValidationError("Invalid historical change path.")
        for item in path:
            validator.validate_string(item, "change.path", max_length=C.MAX_DOCUMENT_VERSION_PATH_ITEM_LENGTH)
        if path[0] not in {"metadata", "structure", "content", "tables"}:
            raise ValidationError("Unsupported historical change root.")
        for prefix in ("previous", "new"):
            exists, value = change[f"{prefix}_exists"], change[f"{prefix}_value"]
            validator.validate_boolean(exists, f"change.{prefix}_exists")
            if not exists and value is not None:
                raise ValidationError("Absent historical values must be null.")
            validate_json_size(value, C.MAX_DOCUMENT_VERSION_CHANGE_VALUE_BYTES, f"change.{prefix}_value")
        expected = {DocumentVersionChangeType.CREATE: (False, True), DocumentVersionChangeType.DELETE: (True, False), DocumentVersionChangeType.UPDATE: (True, True), DocumentVersionChangeType.REORDER: (True, True)}
        if (change["previous_exists"], change["new_exists"]) != expected[operation]:
            raise ValidationError("Historical change existence flags do not match operation.")
        return change

    @classmethod
    def validate_delta(cls, changes):
        if not isinstance(changes, list) or not 1 <= len(changes) <= C.MAX_DOCUMENT_VERSION_DELTA_CHANGES:
            raise ValidationError("Invalid historical delta change count.")
        total_bytes = 2
        for sequence, change in enumerate(changes, start=1):
            cls.validate_change(change)
            if change["sequence"] != sequence:
                raise ValidationError("Historical change sequence is not contiguous.")
            total_bytes += validate_json_size(change, C.MAX_DOCUMENT_VERSION_DELTA_BYTES, "change") + (1 if sequence > 1 else 0)
            if total_bytes > C.MAX_DOCUMENT_VERSION_DELTA_BYTES:
                raise ValidationError("Historical delta size limit exceeded.")
        return changes