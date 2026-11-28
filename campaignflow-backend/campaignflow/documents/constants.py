from campaignflow.documents.enums import (
    DocumentSectionType, DocumentStatus, DocumentFieldType,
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
    "name", "-name",
    "created_at", "-created_at",
    "updated_at", "-updated_at",
    "category", "-category",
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
    DocumentSectionType.REFERENCE: DocumentFieldType.REFERENCE,
}


# Document configuration

DOCUMENT_PAGE_SIZE = 20
DOCUMENT_MAX_PAGE_SIZE = 100

MAX_DOCUMENT_CONTENT_BYTES = 5 * 1024 * 1024
MAX_DOCUMENT_TABLE_ROWS = 5000
MAX_DOCUMENT_TOTAL_ROWS = 10000

DOCUMENT_STATUS_TRANSITIONS = {
    DocumentStatus.DRAFT: frozenset({
        DocumentStatus.IN_PROGRESS,
    }),
    DocumentStatus.IN_PROGRESS: frozenset({
        DocumentStatus.DRAFT,
        DocumentStatus.COMPLETED,
    }),
    DocumentStatus.COMPLETED: frozenset({
        DocumentStatus.IN_PROGRESS,
    }),
}

DOCUMENT_EDITABLE_STATUSES = frozenset({
    DocumentStatus.DRAFT,
    DocumentStatus.IN_PROGRESS,
})

DOCUMENT_TEXT_FIELD_TYPES = frozenset({
    DocumentFieldType.TEXT,
    DocumentFieldType.LONG_TEXT,
    DocumentFieldType.RICH_TEXT,
})


# Rich text configuration

MAX_RICH_TEXT_BYTES = 1024 * 1024
MAX_RICH_TEXT_NODES = 10000
MAX_RICH_TEXT_DEPTH = 20
MAX_RICH_TEXT_LENGTH = 500000

RICH_TEXT_NODE_TYPES = frozenset({
    "doc",
    "paragraph",
    "heading",
    "text",
    "bulletList",
    "orderedList",
    "listItem",
    "blockquote",
    "codeBlock",
    "horizontalRule",
    "hardBreak",
})

RICH_TEXT_MARK_TYPES = frozenset({
    "bold",
    "italic",
    "underline",
    "strike",
    "code",
    "link",
    "textStyle",
    "highlight",
})

RICH_TEXT_ALIGNMENTS = frozenset({
    "left", "center", "right", "justify",
})

RICH_TEXT_URL_SCHEMES = frozenset({
    "http", "https", "mailto",
})

RICH_TEXT_HEADING_LEVELS = frozenset({
    1, 2, 3, 4, 5, 6,
})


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
    DocumentFieldType.INTEGER,
    DocumentFieldType.NUMBER,
    DocumentFieldType.DECIMAL,
    DocumentFieldType.CURRENCY,
    DocumentFieldType.PERCENTAGE,
    DocumentFieldType.CALCULATED,
})


# Table column configuration

TABLE_MIN_COLUMN_WIDTH = 60
TABLE_MAX_COLUMN_WIDTH = 1000
TABLE_DEFAULT_COLUMN_WIDTH = 150

TABLE_COLUMN_EXTRA_KEYS = frozenset({
    "formula",
    "aggregation",
    "currency",
    "currency_column",
    "reference_type",
    "width",
    "format",
})

TABLE_FORMATS = frozenset({
    "default",
    "integer",
    "decimal",
    "currency",
    "percentage",
    "date",
    "datetime",
})

TABLE_SUPPORTED_CURRENCIES = frozenset({
    "EUR", "USD", "GBP", "BGN", "CHF",
    "CAD", "AUD", "JPY", "RON", "PLN",
})