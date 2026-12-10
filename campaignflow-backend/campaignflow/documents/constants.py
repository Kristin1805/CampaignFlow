from campaignflow.documents.enums import (
    DocumentSectionType, DocumentStatus, DocumentFieldType,
    DocumentVersionOperationType, DocumentVersionEntityType,
)


# Template configuration

TEMPLATE_SCHEMA_VERSION = 1

MAX_TEMPLATE_SECTIONS = 100
MAX_TABLE_COLUMNS = 50
MAX_SECTION_FIELDS = 50
MAX_SELECTION_OPTIONS = 100
MAX_TEMPLATE_STRUCTURE_BYTES = 512 * 1024

DOCUMENT_TEMPLATE_PAGE_SIZE = 20
DOCUMENT_TEMPLATE_MAX_PAGE_SIZE = 100

TEMPLATE_ORDERING_FIELDS = (
    "name", "-name", "created_at", "-created_at",
    "updated_at", "-updated_at", "category", "-category",
)

EMPTY_TEMPLATE_STRUCTURE = {
    "schema_version": TEMPLATE_SCHEMA_VERSION,
    "sections": [],
}

SECTION_FIELD_TYPES = {
    DocumentSectionType.PLAIN_TEXT: DocumentFieldType.TEXT,
    DocumentSectionType.RICH_TEXT: DocumentFieldType.RICH_TEXT,
    DocumentSectionType.NUMBER: DocumentFieldType.NUMBER,
    DocumentSectionType.DATE: DocumentFieldType.DATE,
    DocumentSectionType.SELECT: DocumentFieldType.CHOICE,
    DocumentSectionType.MULTI_SELECT: DocumentFieldType.MULTI_SELECT,
    DocumentSectionType.REFERENCE: DocumentFieldType.REFERENCE,
}


# Document configuration

DOCUMENT_PAGE_SIZE = 20
DOCUMENT_MAX_PAGE_SIZE = 100

MAX_DOCUMENT_CONTENT_BYTES = 5 * 1024 * 1024
MAX_DOCUMENT_TABLE_ROWS = 5000
MAX_DOCUMENT_TOTAL_ROWS = 10000

DOCUMENT_STATUS_TRANSITIONS = {
    DocumentStatus.DRAFT: frozenset({DocumentStatus.IN_PROGRESS}),
    DocumentStatus.IN_PROGRESS: frozenset({DocumentStatus.DRAFT, DocumentStatus.COMPLETED}),
    DocumentStatus.COMPLETED: frozenset({DocumentStatus.IN_PROGRESS}),
}

DOCUMENT_EDITABLE_STATUSES = frozenset({
    DocumentStatus.DRAFT, DocumentStatus.IN_PROGRESS,
})

DOCUMENT_TEXT_FIELD_TYPES = frozenset({
    DocumentFieldType.TEXT, DocumentFieldType.LONG_TEXT,
    DocumentFieldType.RICH_TEXT,
})


# Rich text configuration

MAX_RICH_TEXT_BYTES = 1024 * 1024
MAX_RICH_TEXT_NODES = 10000
MAX_RICH_TEXT_DEPTH = 20
MAX_RICH_TEXT_LENGTH = 500000

RICH_TEXT_NODE_TYPES = frozenset({
    "doc", "paragraph", "heading", "text",
    "bulletList", "orderedList", "listItem",
    "blockquote", "codeBlock", "horizontalRule", "hardBreak",
})

RICH_TEXT_MARK_TYPES = frozenset({
    "bold", "italic", "underline", "strike",
    "code", "link", "textStyle", "highlight",
})

RICH_TEXT_ALIGNMENTS = frozenset({"left", "center", "right", "justify"})

RICH_TEXT_URL_SCHEMES = frozenset({"http", "https", "mailto"})

RICH_TEXT_HEADING_LEVELS = frozenset({1, 2, 3, 4, 5, 6})


# Dynamic table pagination

TABLE_PAGE_SIZE = 50
TABLE_MAX_PAGE_SIZE = 200


# Dynamic table limits

MAX_TABLE_BULK_ROWS = 500
MAX_TABLE_BULK_CELLS = 5000

MAX_TABLE_ROW_BYTES = 256 * 1024
MAX_TABLE_MUTATION_BYTES = 5 * 1024 * 1024

MAX_TABLE_FILTERS = 20
MAX_TABLE_SORT_FIELDS = 5


# Formula engine limits

MAX_TABLE_FORMULA_DEPTH = 10
MAX_TABLE_FORMULA_DEPENDENCIES = 20
MAX_TABLE_FORMULA_OPERANDS = 20
MAX_TABLE_FORMULA_NODES = 100

TABLE_DECIMAL_PLACES = 8
TABLE_MAX_ABSOLUTE_VALUE = 10 ** 18

TABLE_NUMERIC_FIELD_TYPES = frozenset({
    DocumentFieldType.INTEGER, DocumentFieldType.NUMBER,
    DocumentFieldType.DECIMAL, DocumentFieldType.CURRENCY,
    DocumentFieldType.PERCENTAGE, DocumentFieldType.CALCULATED,
})


# Table column configuration

TABLE_MIN_COLUMN_WIDTH = 60
TABLE_MAX_COLUMN_WIDTH = 1000
TABLE_DEFAULT_COLUMN_WIDTH = 150

TABLE_COLUMN_EXTRA_KEYS = frozenset({
    "formula", "aggregation", "currency", "currency_column",
    "reference_type", "width", "format",
})

TABLE_FORMATS = frozenset({
    "default", "integer", "decimal", "currency",
    "percentage", "date", "datetime",
})

TABLE_SUPPORTED_CURRENCIES = frozenset({
    "EUR", "USD", "GBP", "BGN", "CHF",
    "CAD", "AUD", "JPY", "RON", "PLN",
})


# Document version history configuration

DOCUMENT_HISTORY_SCHEMA_VERSION = 1

DOCUMENT_HISTORY_SUPPORTED_SCHEMA_VERSIONS = frozenset({
    DOCUMENT_HISTORY_SCHEMA_VERSION,
})

DOCUMENT_INITIAL_VERSION_NUMBER = 1
DOCUMENT_HISTORY_UNINITIALIZED_VERSION = 0


# Version history pagination

DOCUMENT_VERSION_PAGE_SIZE = 20
DOCUMENT_VERSION_MAX_PAGE_SIZE = 100

DOCUMENT_VERSION_CHANGE_PAGE_SIZE = 50
DOCUMENT_VERSION_CHANGE_MAX_PAGE_SIZE = 200

DOCUMENT_VERSION_ROW_PAGE_SIZE = 50
DOCUMENT_VERSION_ROW_MAX_PAGE_SIZE = 200

DOCUMENT_VERSION_COMPARISON_PAGE_SIZE = 50
DOCUMENT_VERSION_COMPARISON_MAX_PAGE_SIZE = 200


# Snapshot and delta configuration

DOCUMENT_VERSION_SNAPSHOT_INTERVAL = 25
DOCUMENT_VERSION_MAX_DELTA_CHAIN = 50

DOCUMENT_VERSION_SNAPSHOT_ROW_BATCH_SIZE = 200
DOCUMENT_VERSION_CHANGE_BATCH_SIZE = 500
DOCUMENT_VERSION_RESTORE_ROW_BATCH_SIZE = 200
DOCUMENT_VERSION_INITIALIZATION_BATCH_SIZE = 100

DOCUMENT_VERSION_FORCE_SNAPSHOT_OPERATIONS = frozenset({
    DocumentVersionOperationType.INITIALIZE,
    DocumentVersionOperationType.CREATE_DOCUMENT,
    DocumentVersionOperationType.GENERATE_DOCUMENT,
    DocumentVersionOperationType.DUPLICATE_DOCUMENT,
    DocumentVersionOperationType.CHECKPOINT,
    DocumentVersionOperationType.RESTORE_VERSION,
})

DOCUMENT_VERSION_ALLOW_EMPTY_CHANGE_OPERATIONS = frozenset({
    DocumentVersionOperationType.INITIALIZE,
    DocumentVersionOperationType.CREATE_DOCUMENT,
    DocumentVersionOperationType.GENERATE_DOCUMENT,
    DocumentVersionOperationType.DUPLICATE_DOCUMENT,
    DocumentVersionOperationType.CHECKPOINT,
})


# Version history payload limits

MAX_DOCUMENT_VERSION_SUMMARY_LENGTH = 500
MAX_DOCUMENT_VERSION_DESCRIPTION_LENGTH = 5000

MAX_DOCUMENT_VERSION_ENTITY_ID_LENGTH = 100
MAX_DOCUMENT_VERSION_PATH_DEPTH = 30
MAX_DOCUMENT_VERSION_PATH_ITEM_LENGTH = 100

MAX_DOCUMENT_VERSION_METADATA_BYTES = 256 * 1024

MAX_DOCUMENT_VERSION_STRUCTURE_BYTES = MAX_TEMPLATE_STRUCTURE_BYTES
MAX_DOCUMENT_VERSION_CONTENT_BYTES = MAX_DOCUMENT_CONTENT_BYTES
MAX_DOCUMENT_VERSION_ROW_BYTES = MAX_TABLE_ROW_BYTES

MAX_DOCUMENT_VERSION_TABLE_SCHEMA_BYTES = MAX_TEMPLATE_STRUCTURE_BYTES

MAX_DOCUMENT_VERSION_CHANGE_VALUE_BYTES = MAX_DOCUMENT_CONTENT_BYTES
MAX_DOCUMENT_VERSION_DELTA_BYTES = 20 * 1024 * 1024

MAX_DOCUMENT_VERSION_DELTA_CHANGES = 10000

MAX_DOCUMENT_VERSION_REPLAY_BYTES = 100 * 1024 * 1024
MAX_DOCUMENT_VERSION_REPLAY_CHANGES = 50000

MAX_DOCUMENT_VERSION_COMPARISON_RESPONSE_BYTES = 10 * 1024 * 1024
MAX_DOCUMENT_VERSION_COMPARISON_CHANGES = 5000

MAX_DOCUMENT_VERSION_PREVIEW_RESPONSE_BYTES = 5 * 1024 * 1024
MAX_DOCUMENT_VERSION_PREVIEW_CHANGES = 1000

MAX_DOCUMENT_VERSION_VALIDATION_ERRORS = 100

MAX_DOCUMENT_VERSION_TABLES = MAX_TEMPLATE_SECTIONS
MAX_DOCUMENT_VERSION_TABLE_ROWS = MAX_DOCUMENT_TABLE_ROWS
MAX_DOCUMENT_VERSION_TOTAL_ROWS = MAX_DOCUMENT_TOTAL_ROWS
MAX_DOCUMENT_VERSION_TABLE_COLUMNS = MAX_TABLE_COLUMNS


# Version history ordering

DOCUMENT_VERSION_ORDERING_FIELDS = (
    "version_number", "-version_number",
    "created_at", "-created_at",
)

DOCUMENT_VERSION_DEFAULT_ORDERING = "-version_number"

DOCUMENT_VERSION_CHANGE_DEFAULT_ORDERING = "sequence"

DOCUMENT_VERSION_SNAPSHOT_ROW_ORDERING = ("position", "row_id")


# Historical document metadata

DOCUMENT_VERSION_METADATA_FIELDS = (
    "title", "description", "category", "status",
    "owner_id", "template_version_id",
    "period_start", "period_end",
    "is_archived", "archived_at",
)

DOCUMENT_VERSION_RESTORABLE_METADATA_FIELDS = (
    "title", "description", "category", "status",
    "owner_id", "template_version_id",
    "period_start", "period_end",
)

DOCUMENT_VERSION_METADATA_REFERENCE_FIELDS = frozenset({
    "owner_id", "template_version_id",
})

DOCUMENT_VERSION_METADATA_DATE_FIELDS = frozenset({
    "period_start", "period_end",
})

DOCUMENT_VERSION_METADATA_DATETIME_FIELDS = frozenset({
    "archived_at",
})


# Historical state configuration

DOCUMENT_VERSION_STATE_KEYS = frozenset({
    "schema_version", "metadata", "structure", "content", "tables",
})

DOCUMENT_VERSION_TABLE_STATE_KEYS = frozenset({
    "id", "section_id", "columns", "settings",
    "schema_revision", "created_at", "updated_at", "rows",
})

DOCUMENT_VERSION_ROW_STATE_KEYS = frozenset({
    "id", "position", "values", "revision",
    "created_at", "updated_at",
})

DOCUMENT_VERSION_CHANGE_FIELDS = frozenset({
    "sequence", "entity_type", "operation_type",
    "entity_id", "parent_entity_id", "section_id",
    "table_id", "row_id", "column_id", "field_name",
    "path", "previous_value", "new_value",
    "previous_exists", "new_exists",
})


# Historical entity configuration

DOCUMENT_VERSION_TABLE_ENTITY_TYPES = frozenset({
    DocumentVersionEntityType.TABLE,
    DocumentVersionEntityType.TABLE_SETTINGS,
    DocumentVersionEntityType.COLUMN,
    DocumentVersionEntityType.ROW,
    DocumentVersionEntityType.CELL,
    DocumentVersionEntityType.FORMULA,
})

DOCUMENT_VERSION_ROW_ENTITY_TYPES = frozenset({
    DocumentVersionEntityType.ROW,
    DocumentVersionEntityType.CELL,
})

DOCUMENT_VERSION_COLUMN_ENTITY_TYPES = frozenset({
    DocumentVersionEntityType.COLUMN,
    DocumentVersionEntityType.CELL,
    DocumentVersionEntityType.FORMULA,
})

DOCUMENT_VERSION_SECTION_ENTITY_TYPES = frozenset({
    DocumentVersionEntityType.SECTION,
    DocumentVersionEntityType.SECTION_DEFINITION,
    DocumentVersionEntityType.FIELD,
    DocumentVersionEntityType.FIELD_DEFINITION,
    DocumentVersionEntityType.CHECKLIST_ITEM,
})


# Version history exclusions

DOCUMENT_VERSION_EXCLUDED_FIELDS = frozenset({
    "latest_version", "revision", "schema_revision",
    "created_at", "updated_at", "created_by_id", "updated_by_id",
})

DOCUMENT_VERSION_EXCLUDED_PREFERENCE_FIELDS = frozenset({
    "visible_columns", "column_order", "column_widths",
    "sorting", "filters", "page_size",
})


# Version history restoration configuration

DOCUMENT_VERSION_RESTORE_REQUIRES_CONFIRMATION = True
DOCUMENT_VERSION_RESTORE_REQUIRES_EXPECTED_REVISION = True
DOCUMENT_VERSION_RESTORE_REQUIRES_EXPECTED_VERSION = True

DOCUMENT_VERSION_RESTORE_PREVIEW_TOKEN_MAX_AGE = 15 * 60

DOCUMENT_VERSION_RESTORE_PREVIEW_TOKEN_SALT = (
    "campaignflow.documents.version_restore_preview"
)

# Document approval configuration

DOCUMENT_APPROVAL_SUBMISSION_STATUSES = frozenset({
    DocumentStatus.DRAFT,
    DocumentStatus.IN_PROGRESS,
    DocumentStatus.COMPLETED,
})

DOCUMENT_APPROVAL_MATERIAL_METADATA_FIELDS = frozenset({
    "title", "description", "category",
    "template_version_id", "period_start", "period_end",
})

DOCUMENT_APPROVAL_NON_MATERIAL_METADATA_FIELDS = frozenset({
    "status", "owner_id",
})

DOCUMENT_APPROVAL_ARCHIVE_METADATA_FIELDS = frozenset({
    "is_archived", "archived_at",
})

DOCUMENT_APPROVAL_MATERIAL_STATE_KEYS = frozenset({
    "structure", "content", "tables",
})

DOCUMENT_APPROVAL_MATERIAL_TABLE_FIELDS = frozenset({
    "id", "section_id", "columns", "settings", "rows",
})

DOCUMENT_APPROVAL_MATERIAL_ROW_FIELDS = frozenset({
    "id", "position", "values",
})

DOCUMENT_APPROVAL_IGNORED_STATE_FIELDS = frozenset({
    "revision", "schema_revision", "latest_version",
    "created_at", "updated_at",
    "created_by_id", "updated_by_id",
})

DOCUMENT_APPROVAL_NON_MATERIAL_OPERATIONS = frozenset({
    DocumentVersionOperationType.UPDATE_STATUS,
    DocumentVersionOperationType.CHECKPOINT,
})

DOCUMENT_APPROVAL_CONDITIONAL_MATERIAL_OPERATIONS = frozenset({
    DocumentVersionOperationType.UPDATE_METADATA,
})

DOCUMENT_APPROVAL_MATERIAL_OPERATIONS = frozenset({
    DocumentVersionOperationType.UPDATE_CONTENT,
    DocumentVersionOperationType.AUTOSAVE,

    DocumentVersionOperationType.CREATE_SECTION,
    DocumentVersionOperationType.UPDATE_SECTION,
    DocumentVersionOperationType.UPDATE_SECTION_DEFINITION,
    DocumentVersionOperationType.DELETE_SECTION,
    DocumentVersionOperationType.REORDER_SECTIONS,

    DocumentVersionOperationType.CREATE_TABLE,
    DocumentVersionOperationType.UPDATE_TABLE,
    DocumentVersionOperationType.DELETE_TABLE,
    DocumentVersionOperationType.UPDATE_TABLE_SETTINGS,

    DocumentVersionOperationType.CREATE_COLUMN,
    DocumentVersionOperationType.UPDATE_COLUMN,
    DocumentVersionOperationType.DELETE_COLUMN,
    DocumentVersionOperationType.REORDER_COLUMNS,
    DocumentVersionOperationType.UPDATE_COLUMNS,

    DocumentVersionOperationType.CREATE_ROW,
    DocumentVersionOperationType.UPDATE_ROW,
    DocumentVersionOperationType.DELETE_ROW,
    DocumentVersionOperationType.DUPLICATE_ROW,
    DocumentVersionOperationType.REORDER_ROWS,

    DocumentVersionOperationType.UPDATE_CELL,
    DocumentVersionOperationType.BULK_CREATE_ROWS,
    DocumentVersionOperationType.BULK_UPDATE_ROWS,
    DocumentVersionOperationType.BULK_DELETE_ROWS,
    DocumentVersionOperationType.BULK_UPDATE_CELLS,
    DocumentVersionOperationType.PASTE_CELLS,

    DocumentVersionOperationType.UPDATE_FORMULAS,
    DocumentVersionOperationType.RECALCULATE_FORMULAS,
})

DOCUMENT_APPROVAL_FORCE_INVALIDATION_OPERATIONS = frozenset({
    DocumentVersionOperationType.ARCHIVE_DOCUMENT,
    DocumentVersionOperationType.RESTORE_DOCUMENT,
    DocumentVersionOperationType.RESTORE_VERSION,
})

DOCUMENT_APPROVAL_INITIALIZATION_OPERATIONS = frozenset({
    DocumentVersionOperationType.INITIALIZE,
    DocumentVersionOperationType.CREATE_DOCUMENT,
    DocumentVersionOperationType.GENERATE_DOCUMENT,
    DocumentVersionOperationType.DUPLICATE_DOCUMENT,
})

DOCUMENT_APPROVAL_MATERIAL_ENTITY_TYPES = frozenset({
    DocumentVersionEntityType.CONTENT,
    DocumentVersionEntityType.STRUCTURE,

    DocumentVersionEntityType.SECTION,
    DocumentVersionEntityType.SECTION_DEFINITION,
    DocumentVersionEntityType.FIELD,
    DocumentVersionEntityType.FIELD_DEFINITION,
    DocumentVersionEntityType.CHECKLIST_ITEM,

    DocumentVersionEntityType.TABLE,
    DocumentVersionEntityType.TABLE_SETTINGS,
    DocumentVersionEntityType.COLUMN,
    DocumentVersionEntityType.ROW,
    DocumentVersionEntityType.CELL,
    DocumentVersionEntityType.FORMULA,
})

DOCUMENT_APPROVAL_CONDITIONAL_ENTITY_TYPES = frozenset({
    DocumentVersionEntityType.DOCUMENT,
    DocumentVersionEntityType.METADATA,
})

DOCUMENT_APPROVAL_PROJECTION_SCHEMA_VERSION = 1

DOCUMENT_APPROVAL_CLIENT_REVIEW_ENABLED = False

DOCUMENT_APPROVAL_INVALIDATION_REASONS = {
    "material_change": "Document material has changed since submission.",
    "document_archived": "The document has been archived.",
    "document_restored": "The document has been restored.",
    "version_restored": "A historical document version has been restored.",
    "scope_changed": "The document approval scope has changed.",
    "history_inconsistent": "Document version history is inconsistent.",
}