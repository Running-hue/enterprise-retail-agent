from app.validation.evidence import ExecutionEvidence, ExecutionResult, validate_execution_result


def test_success_without_evidence_is_downgraded():
    result = validate_execution_result(ExecutionResult(status="success", answer="Revenue is 10"))
    assert result.status == "incomplete"


def test_answer_number_must_appear_in_evidence():
    evidence = ExecutionEvidence(metric="revenue", value=10, source_tool="test")
    result = validate_execution_result(ExecutionResult(status="success", answer="Revenue is 99", evidence=[evidence]))
    assert result.status == "incomplete"


def test_supported_answer_remains_success():
    evidence = ExecutionEvidence(metric="revenue", value=10, source_tool="test")
    result = validate_execution_result(ExecutionResult(status="success", answer="Revenue is 10", evidence=[evidence]))
    assert result.status == "success"


def test_money_answer_matches_normalized_evidence():
    evidence = ExecutionEvidence(metric="top_country_revenue", value="9025222.08", unit="currency", source_tool="test", supporting_data=[{"raw_value": 9025222.084}])
    result = validate_execution_result(ExecutionResult(status="success", answer="Revenue is 9025222.08", evidence=[evidence]))
    assert result.status == "success"


def test_truly_different_money_is_rejected():
    evidence = ExecutionEvidence(metric="top_country_revenue", value="9025222.08", unit="currency", source_tool="test")
    result = validate_execution_result(ExecutionResult(status="success", answer="Revenue is 9025222.09", evidence=[evidence]))
    assert result.status == "incomplete"


def test_unbacked_numeric_list_marker_is_rejected():
    evidence = ExecutionEvidence(metric="revenue", value=10, unit="currency", source_tool="test")
    result = validate_execution_result(ExecutionResult(status="success", answer="987. Revenue is 10", evidence=[evidence]))
    assert result.status == "incomplete"
