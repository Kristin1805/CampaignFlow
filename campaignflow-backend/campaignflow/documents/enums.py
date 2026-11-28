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