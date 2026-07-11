import re
import sqlite3
from pathlib import Path
from typing import Any

from app.config import DATABASE_PATH


FORBIDDEN = {
    "insert", "update", "delete", "drop", "alter", "create", "attach",
    "detach", "pragma", "replace", "vacuum", "reindex", "truncate",
}


def _connection(database_path: Path = DATABASE_PATH) -> sqlite3.Connection:
    uri = f"file:{database_path.resolve().as_posix()}?mode=ro"
    connection = sqlite3.connect(uri, uri=True)
    connection.row_factory = sqlite3.Row
    return connection


def list_tables(database_path: Path = DATABASE_PATH) -> list[str]:
    with _connection(database_path) as connection:
        rows = connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
        ).fetchall()
    return [row["name"] for row in rows]


def get_table_schema(table_name: str, database_path: Path = DATABASE_PATH) -> dict[str, Any]:
    if table_name not in list_tables(database_path):
        return {"ok": False, "error": "Unknown table", "table": table_name, "columns": []}
    with _connection(database_path) as connection:
        rows = connection.execute(f'PRAGMA table_info("{table_name}")').fetchall()
    return {
        "ok": True,
        "table": table_name,
        "columns": [{"name": row["name"], "type": row["type"], "nullable": not bool(row["notnull"])} for row in rows],
    }


def validate_readonly_sql(sql: str) -> tuple[bool, str]:
    """Reject comments, multiple statements, and every non-read-only SQL verb."""
    if not sql or not sql.strip():
        return False, "SQL is empty"
    if "--" in sql or "/*" in sql or "*/" in sql:
        return False, "SQL comments are not allowed"
    stripped = sql.strip()
    if ";" in stripped.rstrip(";"):
        return False, "Multiple SQL statements are not allowed"
    normalized = stripped.rstrip(";").strip()
    if not re.match(r"^(select|with)\b", normalized, flags=re.IGNORECASE):
        return False, "Only SELECT or WITH queries are allowed"
    tokens = set(re.findall(r"\b[a-z_]+\b", normalized.lower()))
    blocked = sorted(tokens & FORBIDDEN)
    if blocked:
        return False, f"Forbidden SQL keyword: {blocked[0]}"
    return True, "valid read-only SQL"


def execute_readonly_sql(sql: str, row_limit: int = 200, database_path: Path = DATABASE_PATH) -> dict[str, Any]:
    valid, reason = validate_readonly_sql(sql)
    if not valid:
        return {"ok": False, "sql": sql, "columns": [], "rows": [], "row_count": 0, "error": reason}
    limit = max(1, min(int(row_limit), 200))
    wrapped = f"SELECT * FROM ({sql.strip().rstrip(';')}) AS readonly_query LIMIT {limit}"
    try:
        with _connection(database_path) as connection:
            cursor = connection.execute(wrapped)
            rows = [dict(row) for row in cursor.fetchall()]
            columns = [item[0] for item in cursor.description or []]
        return {"ok": True, "sql": sql, "executed_sql": wrapped, "columns": columns, "rows": rows, "row_count": len(rows), "error": ""}
    except Exception as exc:
        return {"ok": False, "sql": sql, "executed_sql": wrapped, "columns": [], "rows": [], "row_count": 0, "error": f"{type(exc).__name__}: {exc}"}
