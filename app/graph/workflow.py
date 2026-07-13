from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter
from typing import Callable
from uuid import uuid4

from langgraph.graph import END, START, StateGraph

from app.agents.analysis_agent import run_analysis_agent
from app.agents.finalizer import finalize_grounded_answer
from app.agents.report_agent import run_report_agent
from app.agents.sql_agent import run_sql_agent
from app.agents.supervisor import route_query
from app.config import DATABASE_PATH, get_agent_mode, load_settings
from app.graph.state import EnterpriseState
from app.tools.memory_tools import remember_success
from app.validation.evidence import ExecutionResult, validate_execution_result


def _tracked(name: str, function: Callable[[EnterpriseState], EnterpriseState]) -> Callable[[EnterpriseState], EnterpriseState]:
    def wrapper(state: EnterpriseState) -> EnterpriseState:
        started = perf_counter()
        print(f"NODE_START {name}")
        try:
            return function(state)
        finally:
            duration = round((perf_counter() - started) * 1000, 2)
            timing = {"node": name, "ended_at": datetime.now(timezone.utc).isoformat(), "duration_ms": duration, "status": state.get("execution_status", "running")}
            state.setdefault("trace", []).append(timing)
            state.setdefault("node_timings", []).append({"node": name, "duration_ms": duration})
            print(f"NODE_END {name} {duration}ms")
    return wrapper


def supervisor_node(state: EnterpriseState) -> EnterpriseState:
    try:
        decision = route_query(state["user_query"], state.get("report_required", False), state["agent_mode"], state)
        state.update(route=decision.route, task_plan=decision.task_plan, analysis_type=decision.analysis_type or "", analysis_params=decision.analysis_params, report_required=decision.report_required, current_step="supervisor", execution_status="running")
        if decision.route == "unsupported":
            state.update(execution_status="incomplete", answer="Unsupported or underspecified retail analytics request.", error="; ".join(decision.missing_information))
    except Exception as exc:
        message = str(exc) if "DASHSCOPE_API_KEY" in str(exc) else f"Supervisor failed: {type(exc).__name__}"
        state.update(route="unsupported", execution_status="failed", answer="", error=message, current_step="supervisor")
    return state


def sql_node(state: EnterpriseState) -> EnterpriseState:
    result = run_sql_agent(state["user_query"], Path(state.get("database_path", DATABASE_PATH)), agent_mode=state["agent_mode"], task_plan=state.get("task_plan"), telemetry=state)
    state["result"] = result.model_dump(mode="json"); state["sql_query"] = result.sql; state["sql_result"] = {"rows": result.data}; state["current_step"] = "sql_agent"
    return state


def analysis_node(state: EnterpriseState) -> EnterpriseState:
    result = run_analysis_agent(state["user_query"], state["analysis_type"], Path(state.get("database_path", DATABASE_PATH)), agent_mode=state["agent_mode"], suggested_params=state.get("analysis_params"), telemetry=state)
    state["result"] = result.model_dump(mode="json"); state["analysis_result"] = {"data": result.data}; state["current_step"] = "analysis_agent"
    return state


def evidence_node(state: EnterpriseState) -> EnterpriseState:
    result = validate_execution_result(ExecutionResult.model_validate(state["result"]))
    state["result"] = result.model_dump(mode="json"); state["evidence"] = [item.model_dump(mode="json") for item in result.evidence]; state["execution_status"] = result.status; state["answer"] = result.answer; state["chart_paths"] = result.chart_paths; state["error"] = "; ".join(result.errors); state["current_step"] = "evidence_validator"
    return state


def grounded_finalizer_node(state: EnterpriseState) -> EnterpriseState:
    result = finalize_grounded_answer(state["user_query"], ExecutionResult.model_validate(state["result"]), state["agent_mode"], state)
    state["result"] = result.model_dump(mode="json"); state["execution_status"] = result.status; state["answer"] = result.answer; state["error"] = "; ".join(result.errors); state["current_step"] = "grounded_finalizer"
    return state


def report_node(state: EnterpriseState) -> EnterpriseState:
    result = run_report_agent(state["user_query"], ExecutionResult.model_validate(state["result"]))
    state["result"] = result.model_dump(mode="json"); state["execution_status"] = result.status; state["report_path"] = result.report_path; state["error"] = "; ".join(result.errors); state["current_step"] = "report_agent"
    return state


def finalize_node(state: EnterpriseState) -> EnterpriseState:
    result = ExecutionResult.model_validate(state.get("result", {"status": state.get("execution_status", "incomplete"), "answer": state.get("answer", ""), "errors": [state.get("error", "")]}))
    state["execution_status"] = result.status; state["answer"] = result.answer; state["current_step"] = "finalize"
    if result.status == "success": remember_success(state["user_query"], result)
    return state


def route_after_supervisor(state: EnterpriseState) -> str: return state["route"]
def route_after_evidence(state: EnterpriseState) -> str: return "ground" if state.get("execution_status") == "success" else "finalize"
def route_after_grounding(state: EnterpriseState) -> str: return "report" if state.get("report_required") and state.get("execution_status") == "success" else "finalize"


def build_workflow():
    workflow = StateGraph(EnterpriseState)
    workflow.add_node("supervisor", _tracked("supervisor", supervisor_node)); workflow.add_node("sql_agent", _tracked("sql_agent", sql_node)); workflow.add_node("analysis_agent", _tracked("analysis_agent", analysis_node)); workflow.add_node("evidence_validator", _tracked("evidence_validator", evidence_node)); workflow.add_node("grounded_finalizer", _tracked("grounded_finalizer", grounded_finalizer_node)); workflow.add_node("report_agent", _tracked("report_agent", report_node)); workflow.add_node("finalize", _tracked("finalize", finalize_node))
    workflow.add_edge(START, "supervisor")
    workflow.add_conditional_edges("supervisor", route_after_supervisor, {"sql_query": "sql_agent", "statistical_analysis": "analysis_agent", "report_workflow": "analysis_agent", "unsupported": "finalize"})
    workflow.add_edge("sql_agent", "evidence_validator"); workflow.add_edge("analysis_agent", "evidence_validator")
    workflow.add_conditional_edges("evidence_validator", route_after_evidence, {"ground": "grounded_finalizer", "finalize": "finalize"})
    workflow.add_conditional_edges("grounded_finalizer", route_after_grounding, {"report": "report_agent", "finalize": "finalize"})
    workflow.add_edge("report_agent", "finalize"); workflow.add_edge("finalize", END)
    return workflow.compile()


graph = build_workflow()


def run_workflow(query: str, report: bool = False, database_path: Path = DATABASE_PATH, agent_mode: str | None = None) -> EnterpriseState:
    started = perf_counter()
    mode = agent_mode or get_agent_mode()
    if mode not in {"qwen", "rules"}: raise ValueError("agent_mode must be qwen or rules")
    settings = load_settings()
    initial: EnterpriseState = {"request_id": str(uuid4()), "agent_mode": mode, "model_name": settings["model"] if mode == "qwen" else "", "llm_used": False, "llm_call_count": 0, "llm_nodes": [], "llm_errors": [], "node_timings": [], "sql_retry_count": 0, "finalizer_retry_count": 0, "messages": [query], "user_query": query, "report_required": report, "retry_count": 0, "trace": [], "database_path": str(database_path)}
    result = graph.invoke(initial)
    result["total_duration_ms"] = round((perf_counter() - started) * 1000, 2)
    return result
