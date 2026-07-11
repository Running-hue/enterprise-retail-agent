from pathlib import Path
from decimal import Decimal

import pytest

from app.graph.workflow import run_workflow
from app.tools.report_tools import generate_word_report
from app.validation.evidence import ExecutionEvidence, ExecutionResult


def test_sql_workflow_end_to_end(retail_db, monkeypatch, tmp_path):
    monkeypatch.setattr("app.graph.workflow.MEMORY_PATH", tmp_path / "memory.jsonl", raising=False)
    state = run_workflow("销售额最高的五个国家是什么？", database_path=retail_db)
    assert state["route"] == "sql_query" and state["execution_status"] == "success" and state["evidence"]


def test_analysis_workflow_end_to_end(retail_db, monkeypatch, tmp_path):
    monkeypatch.setattr("app.tools.analysis_tools.CHART_DIR", tmp_path)
    state = run_workflow("分析英国最近六个月的销售趋势", database_path=retail_db)
    assert state["route"] == "statistical_analysis" and state["execution_status"] == "success"


def test_unsupported_workflow_returns_incomplete(retail_db):
    state = run_workflow("今天天气如何", database_path=retail_db)
    assert state["execution_status"] == "incomplete"


def test_failed_or_incomplete_result_cannot_generate_report():
    for status in ("failed", "incomplete"):
        with pytest.raises(ValueError):
            generate_word_report("query", ExecutionResult(status=status))


def test_word_report_is_generated(tmp_path, monkeypatch):
    monkeypatch.setattr("app.tools.report_tools.REPORT_DIR", tmp_path)
    evidence = ExecutionEvidence(metric="revenue", value=10, unit="currency", source_tool="test", supporting_data=[{"revenue": 10}])
    path = generate_word_report("revenue?", ExecutionResult(status="success", answer="Revenue is 10", evidence=[evidence]), "test.docx")
    assert Path(path).exists()


def test_word_report_money_matches_evidence_format(tmp_path, monkeypatch):
    from docx import Document

    monkeypatch.setattr("app.tools.report_tools.REPORT_DIR", tmp_path)
    evidence = ExecutionEvidence(metric="top_country_revenue", value=Decimal("9025222.08"), unit="currency", source_tool="test")
    path = generate_word_report("revenue?", ExecutionResult(status="success", answer="Revenue is 9025222.08", evidence=[evidence]), "money.docx")
    text = "\n".join(paragraph.text for paragraph in Document(path).paragraphs)
    assert "top_country_revenue: 9025222.08 currency" in text


def test_rfm_workflow_is_evidence_validated(retail_db):
    state = run_workflow("对客户进行 RFM 分群", database_path=retail_db)
    assert state["execution_status"] == "success"
    assert len([item for item in state["evidence"] if item["metric"].startswith("rfm_segment_count.")]) == 5


def test_trace_is_bounded_and_has_no_loop(retail_db):
    state = run_workflow("销售额最高的五个国家是什么？", database_path=retail_db)
    assert len(state["trace"]) <= 5


def test_sensitive_configuration_is_not_in_state(retail_db):
    state = run_workflow("销售额最高的五个国家是什么？", database_path=retail_db)
    serialized = str(state)
    assert "DASHSCOPE_API_KEY" not in serialized and "your_api_key_here" not in serialized
