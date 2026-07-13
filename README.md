# 基于 LangGraph 与 Qwen 的企业零售运营分析 Agent

面向简历展示的真实 UCI Online Retail 分析项目：Qwen 负责自然语言理解、结构化路由、只读 SQL 候选、白名单工具选择和 Evidence-grounded 回答；确定性 Python 代码负责数据计算、安全校验和结果门控。

## 最终架构

```mermaid
flowchart LR
    U[用户] --> ST[Streamlit]
    ST -->|HTTP JSON| API[FastAPI]
    API --> LG[LangGraph]
    CLI[CLI] --> LG
    LG --> QS[Qwen Supervisor]
    QS --> QSQL[Qwen SQL 候选]
    QS --> QTOOL[Qwen 白名单工具选择]
    QSQL --> SV[SQL Validator]
    SV --> DT[确定性 SQLite/Pandas Tools]
    QTOOL --> DT
    DT --> EV[Evidence Validator]
    EV -->|validated success| QF[Qwen Grounded Finalizer]
    QF -->|再次数字校验| OUT[Streamlit / Word 报告]
```

模型不执行任意 Python，不使用 PythonREPL、`eval` 或 `exec`；模型 SQL 必须经过只读校验；业务数字来自真实 SQLite/Pandas 工具；Validator 决定是否允许 success 和正式报告。

## Agent Mode

`.env`：

```dotenv
AGENT_MODE=qwen
DASHSCOPE_API_KEY=your_key
DASHSCOPE_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
QWEN_MODEL=qwen-plus
```

- `qwen`（默认）：真实调用 Qwen；缺 Key 明确失败，不静默降级。
- `rules`：离线测试和无网络调试；LLM 调用数必须为 0。

Qwen 节点：`supervisor`、`sql_agent` 或 `analysis_agent`、`grounded_finalizer`。Report Agent、SQL Validator、六个统计工具和 Evidence Validator 均为确定性代码。

## 数据与工具

真实数据：539,392 条清洗交易，38 个国家，4,371 个已识别客户，3,938 个商品，日期 2010-12-01 至 2011-12-09。

六个工具：销售趋势、国家表现、商品表现、退货率、RFM、异常检测。商品分析默认排除邮费、折扣、手续费和人工调整记录，并在 Evidence 中记录过滤规则。

数据准备：

```cmd
python scripts/download_data.py
python scripts/clean_data.py
python scripts/build_database.py
```

## Evidence 与 SQL 安全

回答数字必须能追溯到 `ExecutionEvidence(metric/value/unit/source_tool/source_query/source_table/filters/supporting_data)`。金额使用 Decimal + ROUND_HALF_UP 两位规则。无 Evidence、工具失败、SQL 缺来源或回答含 Evidence 外数字时不得 success。

SQL 只允许单条 SELECT/WITH，拒绝注释、多语句、DDL/DML、PRAGMA、ATTACH 等；使用 SQLite `mode=ro`、外层最大 200 行。Qwen SQL 最多两次修复，每次候选都重新校验。

## FastAPI

| 路由 | 作用 |
|---|---|
| GET `/api/v1/health` | DB、Workflow、agent_mode |
| GET `/api/v1/metadata` | 数据规模 |
| POST `/api/v1/analyze` | 执行 Agent Workflow |
| GET `/api/v1/charts/{filename}` | 安全图片下载 |
| GET `/api/v1/reports/{filename}` | 安全 Word 下载 |

Swagger：`http://127.0.0.1:8000/docs`。API 返回 request_id、agent_mode、model_name、真实 LLM 调用次数/节点/错误、总耗时、节点耗时和重试次数，不返回 Key、`.env`、traceback 或绝对路径。

## 本地启动

终端 1：

```cmd
conda activate enterprise-retail-env
uvicorn app.api.main:app --host 127.0.0.1 --port 8000
```

终端 2：

```cmd
conda activate enterprise-retail-env
set BACKEND_URL=http://127.0.0.1:8000
streamlit run streamlit_app.py --server.port 8501
```

CLI 可直接调用 Workflow：`python cli.py "对客户进行 RFM 分群"`。

## 评测

```cmd
python scripts/run_evaluation.py --mode rules
python scripts/run_evaluation.py --mode qwen --limit 20
```

实际结果：rules 36 条 route/tool/report/task/evidence/security 指标均 100%，平均 691.16 ms，P95 2203.28 ms，LLM 调用 0。Qwen 实跑 20 条：route 90%，工具 100%，报告标志 100%，任务状态 100%，Evidence grounding 100%，SQL validation 100%，不安全/unsupported 拒绝 100%，平均 7253.10 ms，P95 10077.63 ms，平均 2.8 次模型调用，2 个 route 不匹配。本轮未重跑完整 Qwen 评测；Top-N Evidence 修复后，国家 Top 真实请求生成 5 条独立金额 Evidence 并 success，英国趋势也 success。详见 `docs/EVALUATION_REPORT.md`。

## 测试

```cmd
python -m compileall app scripts tests cli.py streamlit_app.py
python -m pytest -q -p no:cacheprovider --basetemp=D:\Projects\tmp
```

当前 100 项离线测试通过，普通 pytest 强制 rules mode，不调用真实 Qwen。

## Docker

首次运行前必须在宿主机准备 `database/retail.db`。本地开发不强制 Docker：

```cmd
docker compose config
docker compose up --build
```

Compose 启动 API 8000、Streamlit 8501，并挂载 database/data/outputs；Streamlit 通过 `http://api:8000` 访问后端。`.env` 不复制进镜像。本次执行环境没有 Docker CLI，只完成静态配置测试，未宣称容器启动成功。

## 截图占位

- `docs/images/streamlit-overview.png`（待人工补充）
- `docs/images/evidence-details.png`（待人工补充）
- `docs/images/swagger.png`（待人工补充）
- `docs/images/word-report.png`（待人工补充）

## 当前限制与安全说明

当前无用户认证、租户隔离和生产级权限系统，只适合本地/受控环境；SQLite 不面向高并发；Qwen 路由存在随机性；Grounded Finalizer 可能因严格门控返回 incomplete；不宣称完全消除幻觉。`.env`、数据库、原始数据和 outputs 均不提交 Git。
