import re
from decimal import Decimal, InvalidOperation
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.validation.numeric import format_numeric_value, normalize_numeric_value, to_decimal


class ExecutionEvidence(BaseModel):
    metric: str
    value: Any
    unit: str = ""
    source_tool: str
    source_query: str = ""
    source_table: str = ""
    filters: dict[str, Any] = Field(default_factory=dict)
    supporting_data: list[dict[str, Any]] = Field(default_factory=list)


class ExecutionResult(BaseModel):
    status: Literal["success", "incomplete", "failed"]
    answer: str = ""
    evidence: list[ExecutionEvidence] = Field(default_factory=list)
    sql: str = ""
    data: list[dict[str, Any]] = Field(default_factory=list)
    chart_paths: list[str] = Field(default_factory=list)
    report_path: str = ""
    errors: list[str] = Field(default_factory=list)


def _numbers(text: str) -> set[str]:
    normalized: set[str] = set()
    for token in re.findall(r"(?<![\w.])-?\d+(?:\.\d+)?", text):
        try:
            normalized.add(str(Decimal(token).normalize()))
        except InvalidOperation:
            normalized.add(token)
    return normalized


def _supporting_numbers(value: Any, key: str = "") -> set[Decimal]:
    numbers: set[Decimal] = set()
    if isinstance(value, dict):
        for child_key, child_value in value.items():
            numbers.update(_supporting_numbers(child_value, str(child_key)))
    elif isinstance(value, list):
        for child in value:
            numbers.update(_supporting_numbers(child, key))
    elif isinstance(value, (int, float, Decimal)) and not isinstance(value, bool):
        numbers.add(normalize_numeric_value(value, metric=key))
    elif isinstance(value, str):
        for token in _numbers(value):
            numbers.add(to_decimal(token))
    return numbers


def evidence_numeric_values(evidence: list[ExecutionEvidence]) -> set[Decimal]:
    """Collect exact, business-normalized values available to an answer."""
    values: set[Decimal] = set()
    for item in evidence:
        try:
            values.add(normalize_numeric_value(item.value, item.unit, item.metric))
        except ValueError:
            pass
        values.update(_supporting_numbers(item.filters))
        values.update(_supporting_numbers(item.supporting_data))
    return values


def validate_execution_result(result: ExecutionResult) -> ExecutionResult:
    """Downgrade unsupported success results; never manufacture evidence."""
    if result.status != "success":
        return result
    if not result.evidence:
        result.status = "incomplete"
        result.errors.append("A success result requires evidence")
        return result
    if any(not item.source_tool for item in result.evidence):
        result.status = "incomplete"
        result.errors.append("Every evidence item requires a source_tool")
        return result
    if result.sql and any(not item.source_query for item in result.evidence):
        result.status = "incomplete"
        result.errors.append("SQL evidence requires source_query")
        return result
    supported_values = evidence_numeric_values(result.evidence)
    unsupported = {
        token for token in _numbers(result.answer)
        if to_decimal(token) not in supported_values
    }
    if unsupported:
        result.status = "incomplete"
        result.errors.append(f"Answer contains numbers absent from evidence: {sorted(unsupported)}")
    return result
