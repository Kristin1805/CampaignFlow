from django.db import models


class DocumentTemplateCategory(models.TextChoices):
    STRATEGY = "strategy", "Strategy"
    BRIEF = "brief", "Brief"
    CONTENT = "content", "Content"
    SOCIAL_MEDIA = "social_media", "Social media"
    INFLUENCER = "influencer", "Influencer marketing"
    ADVERTISING = "advertising", "Advertising"
    FINANCE = "finance", "Finance"
    ANALYTICS = "analytics", "Analytics"
    FEEDBACK = "feedback", "Feedback"
    PR = "pr", "Public relations"
    EVENTS = "events", "Events"
    OPERATIONS = "operations", "Operations"
    CUSTOM = "custom", "Custom"


class DocumentSectionType(models.TextChoices):
    RICH_TEXT = "rich_text", "Rich text"
    PLAIN_TEXT = "plain_text", "Plain text"
    HEADING = "heading", "Heading"
    TABLE = "table", "Dynamic table"
    CHECKLIST = "checklist", "Checklist"
    KEY_VALUE = "key_value", "Key-value fields"
    NUMBER = "number", "Number"
    DATE = "date", "Date"
    SELECT = "select", "Single selection"
    MULTI_SELECT = "multi_select", "Multiple selection"
    REFERENCE = "reference", "Reference"


class DocumentFieldType(models.TextChoices):
    TEXT = "text", "Text"
    LONG_TEXT = "long_text", "Long text"
    NUMBER = "number", "Number"
    DECIMAL = "decimal", "Decimal"
    CURRENCY = "currency", "Currency"
    PERCENTAGE = "percentage", "Percentage"
    DATE = "date", "Date"
    DATETIME = "datetime", "Date and time"
    URL = "url", "URL"
    BOOLEAN = "boolean", "Boolean"
    CHOICE = "choice", "Choice"
    REFERENCE = "reference", "Reference"
    RICH_TEXT = "rich_text", "Rich text"
    INTEGER = "integer", "Integer"
    MULTI_SELECT = "multi_select", "Multiple selection"
    CALCULATED = "calculated", "Calculated"


class DocumentTemplateStatus(models.TextChoices):
    DRAFT = "draft", "Draft"
    PUBLISHED = "published", "Published"
    ARCHIVED = "archived", "Archived"

class DocumentStatus(models.TextChoices):
    DRAFT = "draft", "Draft"
    IN_PROGRESS = "in_progress", "In progress"
    COMPLETED = "completed", "Completed"


class TableFormulaOperation(models.TextChoices):
    ADD = "add", "Add"
    SUBTRACT = "subtract", "Subtract"
    MULTIPLY = "multiply", "Multiply"
    DIVIDE = "divide", "Divide"
    PERCENTAGE = "percentage", "Percentage"
    MIN = "min", "Min"
    MAX = "max", "Max"
    ROUND = "round", "Round"


class TableAggregationType(models.TextChoices):
    SUM = "sum", "Sum"
    AVG = "avg", "Avg"
    MIN = "min", "Min"
    MAX = "max", "Max"
    COUNT = "count", "Count"
    COUNT_NON_EMPTY = "count_non_empty", "Count non empty"


class TableFilterOperator(models.TextChoices):
    EXACT = "exact", "Exact"
    NOT_EQUAL = "not_equal", "Not equal"
    CONTAINS = "contains", "Contains"
    STARTS_WITH = "starts_with", "Starts with"
    ENDS_WITH = "ends_with", "Ends with"
    GT = "gt", "Gt"
    GTE = "gte", "Gte"
    LT = "lt", "Lt"
    LTE = "lte", "Lte"
    BETWEEN = "between", "Between"
    IN = "in", "In"
    IS_EMPTY = "is_empty", "Is empty"
    IS_NOT_EMPTY = "is_not_empty", "Is not empty"


class TableSortDirection(models.TextChoices):
    ASC = "asc", "Ascending"
    DESC = "desc", "Descending"


class TableReferenceType(models.TextChoices):
    CAMPAIGN = "campaign", "Campaign"
    TASK = "task", "Task"
    WORKSPACE_MEMBER = "workspace_member", "Workspace member"
    CONTENT_ITEM = "content_item", "Content item"


class DocumentVersionStorageType(models.TextChoices):
    SNAPSHOT = "snapshot", "Snapshot"
    DELTA = "delta", "Delta"


class DocumentVersionOperationType(models.TextChoices):
    INITIALIZE = "initialize", "Initialize history"

    CREATE_DOCUMENT = "create_document", "Create document"
    GENERATE_DOCUMENT = "generate_document", "Generate document"
    DUPLICATE_DOCUMENT = "duplicate_document", "Duplicate document"
    UPDATE_METADATA = "update_metadata", "Update metadata"
    UPDATE_STATUS = "update_status", "Update status"
    ARCHIVE_DOCUMENT = "archive_document", "Archive document"
    RESTORE_DOCUMENT = "restore_document", "Restore archived document"

    UPDATE_CONTENT = "update_content", "Update content"
    AUTOSAVE = "autosave", "Autosave"

    CREATE_SECTION = "create_section", "Create section"
    UPDATE_SECTION = "update_section", "Update section"
    UPDATE_SECTION_DEFINITION = "update_section_definition", "Update section definition"
    DELETE_SECTION = "delete_section", "Delete section"
    REORDER_SECTIONS = "reorder_sections", "Reorder sections"

    CREATE_TABLE = "create_table", "Create table"
    UPDATE_TABLE = "update_table", "Update table"
    DELETE_TABLE = "delete_table", "Delete table"
    UPDATE_TABLE_SETTINGS = "update_table_settings", "Update table settings"

    CREATE_COLUMN = "create_column", "Create column"
    UPDATE_COLUMN = "update_column", "Update column"
    DELETE_COLUMN = "delete_column", "Delete column"
    REORDER_COLUMNS = "reorder_columns", "Reorder columns"
    UPDATE_COLUMNS = "update_columns", "Update columns"

    CREATE_ROW = "create_row", "Create row"
    UPDATE_ROW = "update_row", "Update row"
    DELETE_ROW = "delete_row", "Delete row"
    DUPLICATE_ROW = "duplicate_row", "Duplicate row"
    REORDER_ROWS = "reorder_rows", "Reorder rows"

    UPDATE_CELL = "update_cell", "Update cell"
    BULK_CREATE_ROWS = "bulk_create_rows", "Bulk create rows"
    BULK_UPDATE_ROWS = "bulk_update_rows", "Bulk update rows"
    BULK_DELETE_ROWS = "bulk_delete_rows", "Bulk delete rows"
    BULK_UPDATE_CELLS = "bulk_update_cells", "Bulk update cells"
    PASTE_CELLS = "paste_cells", "Paste cells"

    UPDATE_FORMULAS = "update_formulas", "Update formulas"
    RECALCULATE_FORMULAS = "recalculate_formulas", "Recalculate formulas"

    CHECKPOINT = "checkpoint", "Create checkpoint"
    RESTORE_VERSION = "restore_version", "Restore historical version"


class DocumentVersionEntityType(models.TextChoices):
    DOCUMENT = "document", "Document"
    METADATA = "metadata", "Metadata"
    CONTENT = "content", "Content"
    STRUCTURE = "structure", "Structure"

    SECTION = "section", "Section"
    SECTION_DEFINITION = "section_definition", "Section definition"
    FIELD = "field", "Field"
    FIELD_DEFINITION = "field_definition", "Field definition"
    CHECKLIST_ITEM = "checklist_item", "Checklist item"

    TABLE = "table", "Table"
    TABLE_SETTINGS = "table_settings", "Table settings"
    COLUMN = "column", "Column"
    ROW = "row", "Row"
    CELL = "cell", "Cell"
    FORMULA = "formula", "Formula"


class DocumentVersionChangeType(models.TextChoices):
    CREATE = "create", "Create"
    UPDATE = "update", "Update"
    DELETE = "delete", "Delete"
    REORDER = "reorder", "Reorder"