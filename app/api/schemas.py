from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class AnalyzeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    query: str = Field(min_length=1, max_length=2000)
    report_required: bool = False

    @field_validator("query", mode="before")
    @classmethod
    def strip_query(cls, value: Any) -> Any:
        return value.strip() if isinstance(value, str) else value


class AnalyzeResponse(BaseModel):
    status: Literal["success", "incomplete", "failed", "unsupported"]
    answer: str | None = None
    route: str | None = None
    task_plan: list[str] = Field(default_factory=list)
    sql: str = ""
    result_data: list[dict[str, Any]] = Field(default_factory=list)
    evidence: list[dict[str, Any]] = Field(default_factory=list)
    chart_urls: list[str] = Field(default_factory=list)
    report_url: str | None = None
    errors: list[str] = Field(default_factory=list)
    execution_trace: list[dict[str, Any]] = Field(default_factory=list)
    request_id: str = ""
    agent_mode: Literal["qwen", "rules"] = "qwen"
    model_name: str = ""
    llm_used: bool = False
    llm_call_count: int = 0
    llm_nodes: list[str] = Field(default_factory=list)
    llm_errors: list[str] = Field(default_factory=list)
    total_duration_ms: float = 0
    node_timings: list[dict[str, Any]] = Field(default_factory=list)
    sql_retry_count: int = 0
    finalizer_retry_count: int = 0


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    database_ready: bool
    workflow_ready: bool
    version: str = "1.0.0"
    agent_mode: Literal["qwen", "rules"] = "qwen"


class MetadataResponse(BaseModel):
    dataset_name: str = "UCI Online Retail"
    date_start: str
    date_end: str
    transaction_count: int
    country_count: int
    customer_count: int
    product_count: int
    database_ready: bool


class ErrorResponse(BaseModel):
    status: Literal["failed"] = "failed"
    answer: None = None
    route: None = None
    errors: list[str]
