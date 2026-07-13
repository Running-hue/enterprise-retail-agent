from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.api.dependencies import get_database_path, get_workflow
from app.api.main import app
import app.api.routes as api_routes
import app.api.services as api_services


def success_state(query="ok"):
    return {
        "route": "statistical_analysis",
        "task_plan": ["analyze", "validate"],
        "analysis_result": {"data": [{"query": query, "revenue": Decimal("1.01")}]},
        "evidence": [{"metric": "revenue", "value": Decimal("1.01"), "unit": "currency", "source_tool": "test", "source_table": "transactions", "filters": {}, "supporting_data": []}],
        "execution_status": "success",
        "answer": "Revenue is 1.01.",
        "trace": [{"node": "finalize", "ended_at": datetime.now(timezone.utc)}],
        "chart_paths": [],
        "report_path": "",
    }


@pytest.fixture()
def api_client(retail_db):
    app.dependency_overrides[get_database_path] = lambda: retail_db
    app.dependency_overrides[get_workflow] = lambda: (lambda query, report, database: success_state(query))
    with TestClient(app, raise_server_exceptions=False) as client:
        yield client
    app.dependency_overrides.clear()


def test_health_returns_200_and_correct_database_state(api_client):
    response = api_client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database_ready": True, "workflow_ready": True, "version": "1.0.0", "agent_mode": "rules"}


def test_health_reports_missing_database(tmp_path):
    app.dependency_overrides[get_database_path] = lambda: tmp_path / "missing.db"
    with TestClient(app) as client:
        body = client.get("/api/v1/health").json()
    app.dependency_overrides.clear()
    assert body["status"] == "degraded" and body["database_ready"] is False


def test_metadata_has_required_fields(api_client):
    body = api_client.get("/api/v1/metadata").json()
    assert {"dataset_name", "date_start", "date_end", "transaction_count", "country_count", "customer_count", "product_count", "database_ready"} <= set(body)
    assert body["transaction_count"] > 0 and body["database_ready"] is True


def test_missing_metadata_database_is_structured(tmp_path):
    app.dependency_overrides[get_database_path] = lambda: tmp_path / "missing.db"
    with TestClient(app, raise_server_exceptions=False) as client:
        response = client.get("/api/v1/metadata")
    app.dependency_overrides.clear()
    assert response.status_code == 503 and response.json()["status"] == "failed"


@pytest.mark.parametrize("payload", [{"query": ""}, {"query": "   "}, {"query": "x" * 2001}])
def test_invalid_query_returns_422(api_client, payload):
    response = api_client.post("/api/v1/analyze", json=payload)
    assert response.status_code == 422 and response.json()["status"] == "failed"


def test_request_rejects_client_paths_and_secrets(api_client):
    response = api_client.post("/api/v1/analyze", json={"query": "ok", "database_path": "C:\\secret.db", "api_key": "secret"})
    assert response.status_code == 422


def test_analyze_success_serializes_decimal_datetime_numpy_pandas(api_client):
    def workflow(_query, _report, _database):
        state = success_state()
        state["analysis_result"]["data"] = pd.DataFrame([{"money": Decimal("1.01"), "when": pd.Timestamp("2024-01-01"), "integer": np.int64(2), "bad": np.nan}])
        state["evidence"][0]["supporting_data"] = [{"float": np.float64(2.5), "infinite": np.inf}]
        return state
    app.dependency_overrides[get_workflow] = lambda: workflow
    body = api_client.post("/api/v1/analyze", json={"query": "ok"}).json()
    assert body["status"] == "success"
    assert body["result_data"][0] == {"money": "1.01", "when": "2024-01-01T00:00:00", "integer": 2, "bad": None}
    assert body["evidence"][0]["supporting_data"][0] == {"float": 2.5, "infinite": None}


@pytest.mark.parametrize("workflow_status", ["incomplete", "failed"])
def test_analyze_preserves_non_success(api_client, workflow_status):
    def workflow(_query, _report, _database):
        state = success_state(); state["execution_status"] = workflow_status; state["answer"] = ""; state["evidence"] = []; state["error"] = "not complete"; return state
    app.dependency_overrides[get_workflow] = lambda: workflow
    body = api_client.post("/api/v1/analyze", json={"query": "ok"}).json()
    assert body["status"] == workflow_status and body["report_url"] is None


def test_unsupported_is_exposed_as_unsupported(api_client):
    def workflow(_query, _report, _database):
        return {"route": "unsupported", "execution_status": "incomplete", "answer": "unsupported", "error": "unsupported", "trace": []}
    app.dependency_overrides[get_workflow] = lambda: workflow
    assert api_client.post("/api/v1/analyze", json={"query": "weather"}).json()["status"] == "unsupported"


def test_workflow_exception_returns_safe_failed_without_secrets(api_client):
    def workflow(_query, _report, _database):
        raise RuntimeError("DASHSCOPE_API_KEY=secret C:\\private\\.env traceback")
    app.dependency_overrides[get_workflow] = lambda: workflow
    response = api_client.post("/api/v1/analyze", json={"query": "ok"})
    text = response.text
    assert response.json()["status"] == "failed"
    assert "traceback" not in text.lower() and "secret" not in text and "C:\\" not in text and ".env" not in text


def test_dependency_override_and_request_state_isolation(api_client):
    calls = []
    def workflow(query, _report, _database):
        calls.append(query)
        return success_state(query)
    app.dependency_overrides[get_workflow] = lambda: workflow
    first = api_client.post("/api/v1/analyze", json={"query": "first"}).json()
    second = api_client.post("/api/v1/analyze", json={"query": "second"}).json()
    assert calls == ["first", "second"]
    assert first["result_data"][0]["query"] == "first"
    assert second["result_data"][0]["query"] == "second"


def test_workflow_dependency_reuses_compiled_runner():
    assert get_workflow() is get_workflow()


def test_public_urls_hide_absolute_paths(api_client, tmp_path, monkeypatch):
    chart_dir, report_dir = tmp_path / "charts", tmp_path / "reports"
    chart_dir.mkdir(); report_dir.mkdir()
    chart = chart_dir / "trend.png"; chart.write_bytes(b"png")
    report = report_dir / "report.docx"; report.write_bytes(b"docx")
    monkeypatch.setattr(api_services, "CHART_DIR", chart_dir)
    monkeypatch.setattr(api_services, "REPORT_DIR", report_dir)
    def workflow(_query, _report, _database):
        state = success_state(); state["chart_paths"] = [str(chart)]; state["report_path"] = str(report); return state
    app.dependency_overrides[get_workflow] = lambda: workflow
    text = api_client.post("/api/v1/analyze", json={"query": "ok"}).text
    assert str(tmp_path) not in text and "trend.png" in text and "report.docx" in text


@pytest.fixture()
def file_client(tmp_path, monkeypatch, retail_db):
    reports, charts = tmp_path / "reports", tmp_path / "charts"
    reports.mkdir(); charts.mkdir()
    (reports / "valid.docx").write_bytes(b"word")
    (reports / "secret.txt").write_text("secret")
    (charts / "valid.png").write_bytes(b"image")
    (charts / "secret.txt").write_text("secret")
    monkeypatch.setattr(api_routes, "REPORT_DIR", reports)
    monkeypatch.setattr(api_routes, "CHART_DIR", charts)
    app.dependency_overrides[get_database_path] = lambda: retail_db
    with TestClient(app, raise_server_exceptions=False) as client:
        yield client
    app.dependency_overrides.clear()


def test_report_download(file_client):
    response = file_client.get("/api/v1/reports/valid.docx")
    assert response.status_code == 200 and response.content == b"word" and "valid.docx" in response.headers["content-disposition"]


@pytest.mark.parametrize("path", ["..%5Csecret.docx", "secret.txt", "C:%5Csecret.docx"])
def test_report_traversal_and_non_docx_rejected(file_client, path):
    assert file_client.get(f"/api/v1/reports/{path}").status_code in {400, 404}


def test_missing_report_is_404(file_client):
    assert file_client.get("/api/v1/reports/missing.docx").status_code == 404


def test_chart_download(file_client):
    response = file_client.get("/api/v1/charts/valid.png")
    assert response.status_code == 200 and response.content == b"image"


@pytest.mark.parametrize("path", ["..%5Csecret.png", "secret.txt", "C:%5Csecret.png"])
def test_chart_traversal_and_non_image_rejected(file_client, path):
    assert file_client.get(f"/api/v1/charts/{path}").status_code in {400, 404}


def test_missing_chart_is_404(file_client):
    assert file_client.get("/api/v1/charts/missing.png").status_code == 404
