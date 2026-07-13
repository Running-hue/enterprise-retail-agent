from app.graph.workflow import run_workflow


def test_rules_mode_observability_and_unique_request_ids(retail_db, monkeypatch):
    monkeypatch.setattr("app.graph.workflow.remember_success", lambda *_args: False)
    first = run_workflow("对客户进行 RFM 分群", database_path=retail_db, agent_mode="rules")
    second = run_workflow("对客户进行 RFM 分群", database_path=retail_db, agent_mode="rules")
    assert first["request_id"] != second["request_id"]
    assert first["agent_mode"] == "rules"
    assert first["llm_used"] is False and first["llm_call_count"] == 0 and first["llm_nodes"] == []
    assert first["total_duration_ms"] >= 0
    assert first["node_timings"] and all("duration_ms" in item for item in first["node_timings"])
    assert first["analysis_result"] is not second["analysis_result"]


def test_streamlit_source_displays_agent_observability():
    source = open("streamlit_app.py", encoding="utf-8").read()
    for field in ("agent_mode", "model_name", "llm_call_count", "llm_nodes", "total_duration_ms", "node_timings"):
        assert field in source
