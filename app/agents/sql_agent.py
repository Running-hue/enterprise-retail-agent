from pathlib import Path

from app.config import DATABASE_PATH
from app.tools.database_tools import execute_readonly_sql, get_table_schema, validate_readonly_sql
from app.validation.evidence import ExecutionEvidence, ExecutionResult


def build_sql(user_query: str) -> str:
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
    return "SELECT ROUND(SUM(line_revenue), 2) AS total_revenue FROM transactions WHERE is_return = 0"


def run_sql_agent(user_query: str, database_path: Path = DATABASE_PATH, max_repairs: int = 2) -> ExecutionResult:
    """Build and execute bounded read-only SQLite queries."""
    _ = get_table_schema("transactions", database_path)
    sql = build_sql(user_query)
    errors: list[str] = []
    for _attempt in range(max_repairs + 1):
        valid, reason = validate_readonly_sql(sql)
        if not valid:
            errors.append(reason)
            continue
        response = execute_readonly_sql(sql, database_path=database_path)
        if response["ok"]:
            rows = response["rows"]
            if not rows:
                return ExecutionResult(status="incomplete", sql=sql, errors=["SQL returned no rows"])
            evidence = ExecutionEvidence(
                metric="sql_result_rows", value=len(rows), unit="rows", source_tool="execute_readonly_sql",
                source_query=sql, source_table="transactions", supporting_data=rows,
            )
            if "country" in rows[0] and "revenue" in rows[0]:
                answer = "; ".join(f"{row['country']}: {row['revenue']}" for row in rows)
            else:
                answer = str(rows[0])
            return ExecutionResult(status="success", answer=answer, evidence=[evidence], sql=sql, data=rows)
        errors.append(response["error"])
    return ExecutionResult(status="failed", sql=sql, errors=errors or ["SQL repair limit reached"])
