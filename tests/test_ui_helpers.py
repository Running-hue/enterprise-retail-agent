from app.ui_helpers import analysis_context, evidence_summary, kpi_items, node_label, status_label


def test_chinese_status_and_finalize_labels():
    assert status_label("success") == "✅ 分析完成"
    assert "未完成" in status_label("incomplete")
    assert "失败" in status_label("failed")
    assert "暂不支持" in status_label("unsupported")
    assert node_label("finalize") == "分析完成"


def test_evidence_summary_hides_supporting_data():
    evidence = [{"metric": "revenue", "value": "1.01", "unit": "currency", "source_tool": "tool", "source_table": "transactions", "filters": {"country": "UK"}, "supporting_data": [{"raw": 1.005}]}]
    summary = evidence_summary(evidence)
    assert set(summary[0]) == {"metric", "value", "unit", "source_tool", "source_table", "filters"}
    assert "supporting_data" not in summary[0]


def test_analysis_context_and_kpis_come_from_real_state_fields():
    evidence = [{"metric": "top_product_revenue", "value": "1.01", "unit": "currency", "source_tool": "analyze_product_performance", "source_table": "transactions", "filters": {"top_n": 5}}]
    context = analysis_context({"evidence": evidence, "analysis_params": {"top_n": 5}})
    assert context["tools"] == ["analyze_product_performance"]
    assert context["tables"] == ["transactions"]
    assert context["filters"] == [{"top_n": 5}]
    assert kpi_items(evidence)[0]["value"] == "1.01"
