from decimal import Decimal

# Supported two-decimal currencies only; no automatic FX or conversion.
CURRENCY_CODES = ("EUR", "BGN", "USD", "GBP", "CHF", "CAD", "AUD", "NZD", "PLN", "RON", "SEK", "NOK", "DKK", "CZK")
MONEY_DIGITS = 18
MONEY_PLACES = 2
RATE_DIGITS = 12
HOUR_DIGITS = 10
LABOR_COST_DIGITS = 20
MAX_METRIC_COUNT = 1_000_000_000_000
MAX_REPORT_DAYS = 366
MAX_CAPTURE_TASKS = 100
PAGE_SIZE = 30
MAX_PAGE_SIZE = 100
ZERO = Decimal("0.00")
DEFAULT_EXPENSE_CATEGORIES = (
    ("advertising", "Advertising", "advertising"),
    ("content_production", "Content production", "other"),
    ("graphic_design", "Graphic design", "other"),
    ("video_production", "Video production", "other"),
    ("human_resources", "Human resources (non-task overhead)", "external_labor"),
    ("external_contractors", "External contractors", "external_labor"),
    ("software_tools", "Software and tools", "other"),
    ("other", "Other expenses", "other"),
)
COUNT_FIELDS = ("impressions", "reach", "clicks", "engagements", "conversions")
PERFORMANCE_MONEY_FIELDS = ("ad_spend", "revenue", "attributed_cost")
PERFORMANCE_FIELDS = COUNT_FIELDS + PERFORMANCE_MONEY_FIELDS
