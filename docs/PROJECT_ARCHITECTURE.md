# 最终项目架构

```mermaid
flowchart TB
    U[用户] --> ST[Streamlit 前端]
    ST --> API[FastAPI /api/v1]
    CLI[CLI 调试] --> WF[LangGraph Workflow]
    API --> WF
    WF --> QS[Qwen Supervisor 结构化路由/计划]
    QS -->|sql_query| QA[Qwen SQL Agent]
    QS -->|analysis/report| TA[Qwen Tool Selection]
    QS -->|unsupported| FIN[Finalize]
    QA --> SQLV[确定性 SQL 安全校验]
    SQLV --> DB[(SQLite mode=ro)]
    TA --> WL[六个白名单 Pandas/NumPy Tools]
    DB --> E[ExecutionEvidence]
    WL --> E
    E --> V[确定性 Evidence Validator]
    V -->|success| GF[Qwen Grounded Finalizer]
    GF --> V2[再次数字校验]
    V2 -->|success + report| R[确定性 Word Report]
    V2 --> FIN
    R --> FIN
    FIN --> RESP[API Response / Streamlit]
```

## 职责边界

Qwen 仅处理语言理解、Pydantic 结构化决策、只读 SQL 候选、白名单工具参数和基于已验证 Evidence 的表达。SQL 校验/执行、Pandas/NumPy、RFM、Decimal、Evidence 信任决策、报告门控和下载路径安全均由确定性代码控制。

## 有界执行

Supervisor 结构化解析最多重试一次；SQL 初次+最多两次修复；Grounded Finalizer 初次+一次重试；Graph 没有回边。模型不拥有节点名、任意工具或 Python 执行权限。

## 可观测字段

每个请求有唯一 request_id，并记录 agent_mode、model_name、llm_used、llm_call_count、llm_nodes、llm_errors、total_duration_ms、node_timings、sql_retry_count、finalizer_retry_count。只有实际模型调用才增加计数。

## 关键文件

- `app/agents/llm_runtime.py`：统一结构化调用和安全遥测。
- `app/agents/supervisor.py`：qwen/rules 路由。
- `app/agents/sql_agent.py`：候选 SQL→Validator→执行/修复。
- `app/agents/analysis_agent.py`：白名单选择和参数模型。
- `app/agents/finalizer.py`：Evidence-grounded 回答与二次校验。
- `app/graph/workflow.py`：节点、条件边、State 和耗时。
- `app/validation/`：不可由模型绕过的门控。
