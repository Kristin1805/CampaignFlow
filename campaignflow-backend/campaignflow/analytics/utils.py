import hashlib
import json
from datetime import date, datetime
from decimal import Decimal, ROUND_HALF_UP, localcontext
from uuid import UUID

from .constants import ZERO, PERFORMANCE_FIELDS, MAX_METRIC_COUNT

CENT = Decimal("0.01")


def decimal_value(value):
    return Decimal(str(value))


def quantize(value):
    with localcontext() as ctx:
        ctx.prec = 50
        return decimal_value(value).quantize(CENT, rounding=ROUND_HALF_UP)


def labor_cost(hours, hourly_rate):
    with localcontext() as ctx:
        ctx.prec = 50
        return quantize(decimal_value(hours) * decimal_value(hourly_rate))


def ratio(numerator, denominator, multiplier=1):
    if numerator is None or denominator is None or denominator == 0:
        return None
    with localcontext() as ctx:
        ctx.prec = 50
        return quantize(decimal_value(numerator) * multiplier / decimal_value(denominator))


def performance_kpis(metrics):
    spend, revenue, cost = (metrics.get(key) for key in ("ad_spend", "revenue", "attributed_cost"))
    return {
        "ctr_percent": ratio(metrics.get("clicks"), metrics.get("impressions"), 100),
        "conversion_rate_percent": ratio(metrics.get("conversions"), metrics.get("clicks"), 100),
        "engagement_rate_percent": ratio(metrics.get("engagements"), metrics.get("impressions"), 100),
        "cpc": ratio(spend, metrics.get("clicks")),
        "cpm": ratio(spend, metrics.get("impressions"), 1000),
        "cpa": ratio(spend, metrics.get("conversions")),
        "roas": ratio(revenue, spend),
        "roi_percent": ratio(revenue - cost, cost, 100) if revenue is not None and cost is not None else None,
    }


def json_safe(value):
    def default(obj):
        if isinstance(obj, Decimal):
            return str(obj)
        if isinstance(obj, (UUID, date, datetime)):
            return str(obj)
        raise TypeError(type(obj).__name__)
    return json.loads(json.dumps(value, default=default, allow_nan=False, ensure_ascii=False))


def fingerprint(value):
    return hashlib.sha256(json.dumps(json_safe(value), sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8")).hexdigest()


def budget_result(*, budget, planned_expenses, actual_expenses, estimated_labor, actual_labor, unpriced_estimated_hours, unpriced_actual_hours):
    planned_known = quantize(planned_expenses + estimated_labor)
    actual_known = quantize(actual_expenses + actual_labor)
    planned_complete = unpriced_estimated_hours == ZERO
    actual_complete = unpriced_actual_hours == ZERO
    return {
        "budget_total": budget,
        "planned_expenses": quantize(planned_expenses),
        "actual_expenses": quantize(actual_expenses),
        "estimated_labor_cost_known": quantize(estimated_labor),
        "actual_labor_cost_known": quantize(actual_labor),
        "unpriced_estimated_hours": unpriced_estimated_hours,
        "unpriced_actual_hours": unpriced_actual_hours,
        "planned_cost_known": planned_known,
        "actual_cost_known": actual_known,
        "planned_cost_complete": planned_complete,
        "actual_cost_complete": actual_complete,
        "planned_total_cost": planned_known if planned_complete else None,
        "actual_total_cost": actual_known if actual_complete else None,
        "remaining_budget": quantize(budget - actual_known) if budget is not None and actual_complete else None,
        "budget_utilization_percent": ratio(actual_known, budget, 100) if actual_complete else None,
        "known_budget_utilization_percent": ratio(actual_known, budget, 100),
        "budget_overrun": (True if actual_known > budget else False if actual_complete else None) if budget is not None else None,
        "planned_overrun": (True if planned_known > budget else False if planned_complete else None) if budget is not None else None,
    }
