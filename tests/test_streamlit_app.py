from streamlit.testing.v1 import AppTest


def test_streamlit_renders_metadata_and_submits_through_backend_client(monkeypatch):
    monkeypatch.setattr(
        "app.client.backend_client.BackendClient.get_metadata",
        lambda _self: {
            "database_ready": True,
            "transaction_count": 100,
            "date_start": "2023-01-01",
            "date_end": "2023-12-31",
            "country_count": 4,
            "customer_count": 5,
            "product_count": 6,
        },
    )
    monkeypatch.setattr(
        "app.client.backend_client.BackendClient.analyze",
        lambda _self, query, report_required=False: {
            "status": "success",
            "answer": f"已分析：{query}",
            "route": "sql_query",
            "task_plan": ["查询", "校验证据"],
            "sql": "SELECT 1",
            "result_data": [{"value": 1}],
            "evidence": [{"metric": "count", "value": 1, "unit": "rows", "source_tool": "test", "source_table": "transactions", "filters": {}}],
            "chart_urls": [],
            "report_url": None,
            "errors": [],
            "execution_trace": [{"node": "finalize"}],
        },
    )

    app = AppTest.from_file("streamlit_app.py", default_timeout=15).run()
    assert not app.exception
    app.text_input[0].set_value("销售额是多少？")
    next(button for button in app.button if button.label == "开始分析").click().run()
    assert not app.exception
    assert any("Evidence 校验已通过" in item.value for item in app.success)
    assert any("已分析：销售额是多少？" in item.value for item in app.markdown)
