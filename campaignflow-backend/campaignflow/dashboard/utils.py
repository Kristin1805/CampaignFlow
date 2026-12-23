from datetime import datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP, localcontext

from .constants import ZERO


def percent(numerator, denominator):
    if not denominator:
        return None
    with localcontext() as ctx:
        ctx.prec = 50
        return (Decimal(str(numerator)) * 100 / Decimal(str(denominator))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def rounded(value):
    with localcontext() as ctx:
        ctx.prec = 50
        return Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def period_date(value):
    return value.date() if isinstance(value, datetime) else value


def group_start(day, grouping):
    if grouping == "week":
        return day - timedelta(days=day.weekday())
    if grouping == "month":
        return day.replace(day=1)
    return day


def grouped_counts(rows, scope):
    counts = {period_date(row["period"]): row["count"] for row in rows}
    day = scope.date_from
    result = []
    while day <= scope.date_to:
        period = group_start(day, scope.grouping)
        result.append({"period": period, "count": counts.get(period, 0)})
        if scope.grouping == "month":
            day = (period.replace(day=28) + timedelta(days=4)).replace(day=1)
        elif scope.grouping == "week":
            day = period + timedelta(days=7)
        else:
            day += timedelta(days=1)
    return result
