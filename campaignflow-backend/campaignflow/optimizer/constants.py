from datetime import timedelta
from decimal import Decimal

MAX_APPLY_EDITS = 5000
HISTORY_PAGE_SIZE = 20
HISTORY_MAX_PAGE_SIZE = 100
DEADLINE_THRESHOLD = timedelta(hours=48)
SLACK_THRESHOLD = Decimal("2.00")
