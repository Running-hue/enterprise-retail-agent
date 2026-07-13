from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.agents.llm_runtime import invoke_structured
from app.config import DATABASE_PATH
from app.graph.state import EnterpriseState
from app.tools.database_tools import execute_readonly_sql, get_table_schema, validate_readonly_sql
from app.validation.evidence import ExecutionEvidence, ExecutionResult
from app.validation.numeric import format_numeric_value, normalize_numeric_value


class SQLCandidate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    sql: str = Field(min_length=1, max_length=5000)
    expected_columns: list[str] = Field(default_factory=list, max_length=30)
    explanation: str = ""


def build_sql(user_query: str) -> str:
    """Deterministic rules-mode SQL templates."""
    text = user_query.lower()
    if "国家" in text or "countr" in text:
        return """SELECT country, ROUND(SUM(line_revenue), 2) AS revenue
FROM transactions
WHERE is_return = 0
GROUP BY country
ORDER BY revenue DESC
LIMIT 5"""
    if "订单" in text or "order" in text:
        return "SELECT COUNT(DISTINCT invoice_no) AS order_count FROM transactions WHERE is_return = 0"
    if "客户" in text or "customer" in text:
        return "SELECT COUNT(DISTINCT customer_id) AS customer_count FROM transactions WHERE customer_id <> 'guest'"
    if "商品" in text or "product" in text:
        return """SELECT stock_code, description, ROUND(SUM(line_revenue), 2) AS revenue
FROM transactions WHERE is_return = 0 GROUP BY stock_code, description ORDER BY revenue DESC LIMIT 5"""
    return "SELECT ROUND(SUM(line_revenue), 2) AS total_revenue FROM transactions WHERE is_return = 0"


ORDINAL_COLUMNS = {"rank", "row_number", "position", "index"}


def _numeric_semantics(column: str) -> tuple[str, str]:
    key = column.lower()
    if any(token in key for token in ("revenue", "sales", "amount", "price", "monetary")):
        return "currency", f"sql_metric.{column}"
    if any(token in key for token in ("count", "orders", "customers", "quantity", "rows")):
        return "count", f"sql_metric.{column}"
    if any(token in key for token in ("percent", "percentage")):
        return "percent", f"sql_metric.{column}"
    if any(token in key for token in ("rate", "ratio")):
        return "rate", f"sql_metric.{column}"
    return "", f"sql_metric.{column}"


def _sql_evidence(rows: list[dict[str, Any]], sql: str) -> list[ExecutionEvidence]:
    evidence: list[ExecutionEvidence] = []
    for row in rows:
        filters = {key: value for key, value in row.items() if not isinstance(value, (int, float))}
        for column, raw_value in row.items():
            if column.lower() in ORDINAL_COLUMNS or isinstance(raw_value, bool) or not isinstance(raw_value, (int, float)):
                continue
            unit, metric = _numeric_semantics(column)
            value = normalize_numeric_value(raw_value, unit=unit, metric=metric)
            evidence.append(ExecutionEvidence(
                metric=metric, value=value, unit=unit, source_tool="execute_readonly_sql",
                source_query=sql, source_table="transactions", filters=filters,
                supporting_data=[{"column": column, "raw_value": raw_value, **filters}],
            ))
    if not evidence:
        evidence.append(ExecutionEvidence(
            metric="sql_result_rows", value=len(rows), unit="rows", source_tool="execute_readonly_sql",
            source_query=sql, source_table="transactions", supporting_data=rows,
        ))
    return evidence


def _answer_from_rows(rows: list[dict[str, Any]]) -> str:
    lines: list[str] = []
    for row in rows:
        labels = [str(value) for key, value in row.items() if key.lower() not in ORDINAL_COLUMNS and not isinstance(value, (int, float))]
        metrics = []
        for column, value in row.items():
            if column.lower() in ORDINAL_COLUMNS or isinstance(value, bool) or not isinstance(value, (int, float)):
                continue
            unit, metric = _numeric_semantics(column)
            metrics.append(f"{column}={format_numeric_value(value, unit, metric)}")
        content = ": ".join(part for part in (", ".join(labels), ", ".join(metrics)) if part)
        if content:
            lines.append(f"- {content}")
    return "\n".join(lines)


def run_sql_agent(
    user_query: str,
    database_path: Path = DATABASE_PATH,
    max_repairs: int = 2,
    agent_mode: str = "rules",
    task_plan: list[str] | None = None,
    telemetry: EnterpriseState | None = None,
) -> ExecutionResult:
    schema = get_table_schema("transactions", database_path)
    state = telemetry if telemetry is not None else {}
    errors: list[str] = []
    sql = build_sql(user_query) if agent_mode == "rules" else ""
    for attempt in range(max_repairs + 1):
        if agent_mode == "qwen":
            feedback = errors[-1] if errors else "none"
            prompt = f"""Generate one read-only SQLite query for a retail analytics request.
Only SELECT or WITH is allowed. No comments, multiple statements, PRAGMA, DDL, DML, ATTACH, or local paths.
Schema: {schema}
User query: {user_query}
Task plan: {task_plan or []}
Previous safe validation/execution error: {feedback}
Return SQL, expected_columns, and a short explanation."""
            try:
                sql = invoke_structured(state, "sql_agent", SQLCandidate, prompt).sql
            except Exception as exc:
                errors.append(f"Qwen SQL generation failed: {type(exc).__name__}")
                state["sql_retry_count"] = attempt
                continue
        valid, reason = validate_readonly_sql(sql)
        if not valid:
            errors.append(reason)
            state["sql_retry_count"] = attempt
            if agent_mode == "rules":
                break
            continue
        response = execute_readonly_sql(sql, database_path=database_path)
        if response["ok"]:
            rows = response["rows"]
            if not rows:
                return ExecutionResult(status="incomplete", sql=sql, errors=["SQL returned no rows"])
            state["sql_retry_count"] = attempt
            evidence = _sql_evidence(rows, sql)
            return ExecutionResult(status="success", answer=_answer_from_rows(rows), evidence=evidence, sql=sql, data=rows)
        errors.append(response["error"])
        state["sql_retry_count"] = attempt
        if agent_mode == "rules":
            break
    return ExecutionResult(status="failed", sql=sql, errors=errors or ["SQL repair limit reached"])
