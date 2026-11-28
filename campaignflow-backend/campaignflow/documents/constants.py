from campaignflow.documents.enums import DocumentSectionType, DocumentStatus, DocumentFieldType

MAX_TEMPLATE_SECTIONS = 100
MAX_TABLE_COLUMNS = 50
MAX_SECTION_FIELDS = 50
MAX_SELECTION_OPTIONS = 100
MAX_TEMPLATE_STRUCTURE_BYTES = 512 * 1024

DOCUMENT_TEMPLATE_PAGE_SIZE = 20
DOCUMENT_TEMPLATE_MAX_PAGE_SIZE = 100

TEMPLATE_SCHEMA_VERSION = 1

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
    DocumentSectionType.PLAIN_TEXT: "text",
    DocumentSectionType.RICH_TEXT: "long_text",
    DocumentSectionType.NUMBER: "number",
    DocumentSectionType.DATE: "date",
    DocumentSectionType.SELECT: "choice",
    DocumentSectionType.REFERENCE: "reference",
}


MAX_DOCUMENT_CONTENT_BYTES = 5 * 1024 * 1024
MAX_DOCUMENT_TABLE_ROWS = 1000
MAX_DOCUMENT_TOTAL_ROWS = 5000

DOCUMENT_STATUS_TRANSITIONS = {
    DocumentStatus.DRAFT: {
        DocumentStatus.IN_PROGRESS,
    },
    DocumentStatus.IN_PROGRESS: {
        DocumentStatus.DRAFT,
        DocumentStatus.COMPLETED,
    },
    DocumentStatus.COMPLETED: {
        DocumentStatus.IN_PROGRESS,
    },
}

SECTION_FIELD_TYPES[DocumentSectionType.RICH_TEXT] = DocumentFieldType.RICH_TEXT

MAX_RICH_TEXT_BYTES = 1024 * 1024
MAX_RICH_TEXT_NODES = 10000
MAX_RICH_TEXT_DEPTH = 20
MAX_RICH_TEXT_LENGTH = 500000

RICH_TEXT_NODE_TYPES = {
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
}

RICH_TEXT_MARK_TYPES = {
    "bold",
    "italic",
    "underline",
    "strike",
    "code",
    "link",
    "textStyle",
    "highlight",
}

RICH_TEXT_ALIGNMENTS = {
    "left",
    "center",
    "right",
    "justify",
}

RICH_TEXT_URL_SCHEMES = {
    "http",
    "https",
    "mailto",
}

RICH_TEXT_HEADING_LEVELS = {1, 2, 3, 4, 5, 6}

DOCUMENT_TEXT_FIELD_TYPES = {
    DocumentFieldType.TEXT,
    DocumentFieldType.LONG_TEXT,
    DocumentFieldType.RICH_TEXT,
}

DOCUMENT_EDITABLE_STATUSES = {
    DocumentStatus.DRAFT,
    DocumentStatus.IN_PROGRESS,
}