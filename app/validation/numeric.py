from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import re
from typing import Any


MONEY_QUANTUM = Decimal("0.01")
PERCENT_QUANTUM = Decimal("0.01")
RATIO_QUANTUM = Decimal("0.0001")

COUNT_UNITS = {"count", "customers", "orders", "rows", "days", "lines", "products"}
MONEY_UNITS = {"money", "currency", "revenue", "sales"}
PERCENT_UNITS = {"percent", "percentage", "%"}


def to_decimal(value: Any) -> Decimal:
    """Convert through string representation to avoid binary-float comparison."""
    if isinstance(value, Decimal):
        return value
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise ValueError(f"Not a numeric value: {value!r}") from exc


def quantize_money(value: Any) -> Decimal:
    return to_decimal(value).quantize(MONEY_QUANTUM, rounding=ROUND_HALF_UP)


def quantize_percentage(value: Any) -> Decimal:
    return to_decimal(value).quantize(PERCENT_QUANTUM, rounding=ROUND_HALF_UP)


def normalize_numeric_value(value: Any, unit: str = "", metric: str = "") -> Decimal:
    """Normalize a numeric value according to explicit business semantics."""
    unit_key, metric_key = unit.lower(), metric.lower()
    metric_tokens = set(filter(None, re.split(r"[^a-z0-9]+", metric_key)))
    if unit_key in MONEY_UNITS or metric_tokens & {"revenue", "sales", "monetary", "price", "amount"}:
        return quantize_money(value)
    if unit_key in COUNT_UNITS or metric_tokens & {"count", "customers", "orders", "rows", "days", "lines", "products"}:
        return to_decimal(value).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    if unit_key in PERCENT_UNITS or "percent" in metric_tokens:
        return quantize_percentage(value)
    if unit_key in {"ratio", "rate"} or metric_tokens & {"ratio", "rate"}:
        return to_decimal(value).quantize(RATIO_QUANTUM, rounding=ROUND_HALF_UP)
    return to_decimal(value).normalize()


def numeric_values_equal(left: Any, right: Any, precision: Decimal | None = None) -> bool:
    """Compare using an explicit quantum, never a broad floating tolerance."""
    left_value, right_value = to_decimal(left), to_decimal(right)
    if precision is not None:
        left_value = left_value.quantize(precision, rounding=ROUND_HALF_UP)
        right_value = right_value.quantize(precision, rounding=ROUND_HALF_UP)
    return left_value == right_value


def format_numeric_value(value: Any, unit: str = "", metric: str = "") -> str:
    normalized = normalize_numeric_value(value, unit, metric)
    metric_tokens = set(filter(None, re.split(r"[^a-z0-9]+", metric.lower())))
    if unit.lower() in MONEY_UNITS or metric_tokens & {"revenue", "sales", "monetary", "price", "amount"}:
        return f"{normalized:.2f}"
    if unit.lower() in PERCENT_UNITS or "percent" in metric_tokens:
        return f"{normalized:.2f}"
    if unit.lower() in COUNT_UNITS or metric_tokens & {"count", "customers", "orders", "rows", "days", "lines", "products"}:
        return str(int(normalized))
    return format(normalized, "f")
