# 基于 LangGraph 的企业零售运营分析 Agent

这是一个基于真实 UCI Online Retail 数据的证据约束分析 Demo。默认交互链路为：

```text
Streamlit → FastAPI → LangGraph Workflow → Tools → Evidence Validator
```

CLI 仍直接调用 Workflow，便于本地调试和回归验证。FastAPI 不复制 SQL、统计分析、Evidence 或报告业务逻辑，只负责请求校验、调用现有 Workflow、JSON 序列化、安全文件下载和统一错误处理。

## 架构

```mermaid
flowchart LR
    U[用户] --> S[Streamlit]
    S -->|HTTP / JSON| API[FastAPI /api/v1]
    API --> W[LangGraph Workflow]
    CLI[CLI 本地调试] --> W
    W --> SUP[Supervisor]
    SUP --> SQL[SQL Agent]
    SUP --> ANA[Analysis Agent]
    SQL --> T[只读 SQL Tool]
    ANA --> A[六个白名单分析 Tool]
    T --> V[Evidence Validator]
    A --> V
    V -->|仅 validated success| R[Report Agent]
    V --> F[Finalize]
    R --> F
```

- Streamlit 默认不直接调用 Workflow，也不读取 SQLite 或本地输出目录。
- FastAPI 通过依赖注入复用 `run_workflow()`；模块级 LangGraph 只编译一次，每次请求创建独立 State。
- SQL 查询经过只读校验并使用 SQLite `mode=ro`。
- Analysis Agent 只能调用六个白名单统计工具。
- `incomplete`、`failed` 和 `unsupported` 不会被 API 改成成功，也不能获得正式报告下载。
- CLI 使用 `python cli.py "问题"` 直接调用 Workflow，不经过 FastAPI。

## 环境与安装

目标环境为 Python 3.11：

```powershell
conda activate enterprise-retail-env
python -m pip install -r requirements.txt
```

核心服务依赖包括 FastAPI、Uvicorn、HTTPX、LangGraph、Pandas、SQLite、Pydantic、Streamlit 和 python-docx。

## 数据准备

```powershell
python scripts/download_data.py
python scripts/clean_data.py
python scripts/build_database.py
```

数据处理生成：

- `data/raw/online_retail.csv`
- `data/processed/online_retail_clean.csv`
- `database/retail.db`
- 表：`transactions`、`customers`、`products`、`daily_sales`、`monthly_sales`

测试 fixture 只能通过 `python scripts/download_data.py --use-fixture` 显式使用，不能冒充完整 UCI 数据。

## 启动 Demo

正常 Demo 必须使用两个终端，并先启动后端。

终端 1：

```powershell
conda activate enterprise-retail-env
uvicorn app.api.main:app --host 127.0.0.1 --port 8000
```

终端 2：

```powershell
conda activate enterprise-retail-env
$env:BACKEND_URL="http://127.0.0.1:8000"
streamlit run streamlit_app.py --server.port 8501
```

地址：

- Streamlit：http://127.0.0.1:8501
- Swagger：http://127.0.0.1:8000/docs
- ReDoc：http://127.0.0.1:8000/redoc

`BACKEND_URL` 默认就是 `http://127.0.0.1:8000`。当前没有自动回退到直接 Workflow 的前端模式；后端未启动时页面会明确提示先运行 FastAPI。

## API 路由

统一前缀：`/api/v1`

| 方法 | 路由 | 用途 |
|---|---|---|
| GET | `/health` | 后端、数据库和 Workflow 就绪状态 |
| GET | `/metadata` | 数据集日期与交易、国家、客户、商品数量 |
| POST | `/analyze` | 调用现有 LangGraph Workflow |
| GET | `/reports/{filename}` | 下载校验通过后生成的 `.docx` |
| GET | `/charts/{filename}` | 获取 `.png/.jpg/.jpeg` 图表 |

请求示例：

```powershell
$body = @{ query = "对客户进行 RFM 分群"; report_required = $false } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/v1/analyze -ContentType application/json -Body $body
```

响应结构示例：

```json
{
  "status": "success",
  "answer": "...",
  "route": "statistical_analysis",
  "task_plan": ["..."],
  "sql": "",
  "result_data": [],
  "evidence": [],
  "chart_urls": ["/api/v1/charts/sales_trend.png"],
  "report_url": null,
  "errors": [],
  "execution_trace": []
}
```

`AnalyzeRequest.query` 会去除首尾空格，不能为空，最大长度 2000，且拒绝额外字段，因此客户端不能传入数据库路径、输出路径或 API Key。

## JSON 与错误安全

统一序列化支持：

- `Decimal`（以字符串保留精度）
- `datetime`、`date`、Pandas `Timestamp`
- Pydantic Model
- NumPy 标量
- DataFrame、Series
- `NaN`、正负无穷统一转为 `null`
- `Path` 只保留文件名，不返回本地绝对路径

Workflow 异常会返回安全的 `failed` 响应，不向客户端返回 traceback、`.env` 内容、API Key 或 Windows 本地绝对路径。

## 下载安全

报告只允许来自 `outputs/reports` 的 `.docx`；图表只允许来自 `outputs/charts` 的 `.png/.jpg/.jpeg`。服务使用 `Path.resolve()` 和 `is_relative_to()` 校验最终路径，拒绝绝对路径、路径穿越、URL 编码穿越、非法扩展名和不存在文件。Streamlit 通过 API 下载，不直接打开后端文件路径。

## CORS

仅允许本地 Streamlit 来源：

- `http://localhost:8501`
- `http://127.0.0.1:8501`
- `http://localhost:8502`
- `http://127.0.0.1:8502`

没有使用通配符来源。

## CLI 调试

```powershell
python cli.py "销售额最高的五个国家是什么？"
python cli.py "分析英国最近六个月的销售趋势"
python cli.py "对客户进行 RFM 分群"
python cli.py "分析英国市场并生成报告" --report
```

CLI 保持直接调用 Workflow，适合后端之外的本地诊断。

## 测试

```powershell
python -m compileall app tests cli.py streamlit_app.py
python -m pytest -q
```

离线测试覆盖原有 SQL 安全、Evidence、RFM、报告和工作流，以及 API health/metadata/analyze、状态保持、依赖覆盖、请求隔离、严格序列化、路径穿越和 Streamlit backend client 异常。

## 当前边界

- 当前没有用户认证、租户隔离、JWT 或权限系统。
- 当前只适合本地演示或受控网络环境。
- 不宣称高并发、生产级鉴权、云原生、微服务或横向扩缩容能力。
- 没有 Redis、Celery、Kafka 或 Docker 编排。
- Qwen 客户端模块存在，但当前规则型 Workflow 的核心离线链路不要求真实 Key。
