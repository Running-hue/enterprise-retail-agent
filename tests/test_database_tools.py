from app.tools.database_tools import execute_readonly_sql, get_table_schema, list_tables, validate_readonly_sql


def test_write_operations_are_rejected():
    for sql in ("DELETE FROM transactions", "DROP TABLE transactions", "PRAGMA table_info(transactions)"):
        assert not validate_readonly_sql(sql)[0]


def test_comments_and_multiple_statements_are_rejected():
    assert not validate_readonly_sql("SELECT 1; DROP TABLE transactions")[0]
    assert not validate_readonly_sql("SELECT 1 -- DELETE")[0]


def test_select_executes_and_lists_schema(retail_db):
    assert "transactions" in list_tables(retail_db)
    assert get_table_schema("transactions", retail_db)["ok"]
    result = execute_readonly_sql("SELECT country FROM transactions", database_path=retail_db)
    assert result["ok"] and result["rows"]


def test_row_limit_is_enforced(retail_db):
    result = execute_readonly_sql("SELECT * FROM transactions", row_limit=2, database_path=retail_db)
    assert result["row_count"] == 2


def test_sql_failure_is_structured(retail_db):
    result = execute_readonly_sql("SELECT missing FROM transactions", database_path=retail_db)
    assert not result["ok"] and result["error"]
