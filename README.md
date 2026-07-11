# 基于 LangGraph 的企业零售运营分析工作流 Agent

一个面向简历展示的独立企业数据项目：将自然语言零售问题路由到只读 SQL 或统计分析白名单工具，以结构化 Evidence 约束结论，并可生成 Word 运营报告和 Streamlit 交互页面。

## 项目背景与业务目标

零售运营团队经常需要回答国家销售排名、趋势、商品退货、RFM 客群和异常日期等问题。本项目把这些任务组织成可追踪、可验证、有限执行的 LangGraph 工作流，而不是允许模型任意执行代码。

支持示例：

- 销售额最高的五个国家是什么？
- 分析英国最近六个月的销售趋势。
- 哪些商品退货率最高？
- 对客户进行 RFM 分群。
- 分析英国市场并生成 Word 运营报告。
- 找出销售异常日期并给出业务建议。

## 架构

```mermaid
flowchart LR
    U[用户 / CLI / Streamlit] --> S[Supervisor]
    S -->|sql_query| SQL[SQL Agent]
    S -->|statistical_analysis| A[Analysis Agent]
    S -->|report_workflow| A
    S -->|unsupported| F[Finalize]
    SQL --> V[Evidence Validator]
    A --> V
    V -->|validated success + report| R[Report Agent]
    V -->|other| F
    R --> F
    F --> M[(Success-only memory)]
```

## 技术栈

- Python 3.11
- LangGraph、LangChain OpenAI、Qwen（可选在线增强）
- SQLite、Pandas、NumPy
- Matplotlib
- Pydantic v2 structured evidence
- python-docx
- Streamlit
- pytest

项目没有 PythonREPL、`eval` 或 `exec`，也不依赖棒球业务代码。

## 数据来源

生产数据来源是 UCI Online Retail，dataset ID `352`，典型字段包括发票、商品、数量、日期、价格、客户和国家。`tests/fixtures/retail_fixture.csv` 是确定性小型测试数据，只用于离线测试，不能代表完整 UCI 数据。

## 数据清洗

- 字段统一为 snake_case；
- `invoice_date` 转换为 datetime；
- `line_revenue = quantity * unit_price`；
- 发票号以 `C` 开头或数量为负时标记 `is_return`；
- 删除无效日期、零数量和非正价格；
- 缺失 CustomerID 显式标记为 `guest`。

## SQLite 表结构

| 表 | 用途 |
|---|---|
| `transactions` | 清洗后的交易明细和退货标记 |
| `customers` | 客户首末购买、订单数、净销售额 |
| `products` | 商品数量、订单、净销售和退货行数 |
| `daily_sales` | 日销售额、订单和客户聚合 |
| `monthly_sales` | 月销售额、订单和客户聚合 |

`transactions` 对日期、客户、商品、国家和发票号建立索引。

## Agent 工作流

Supervisor 的路由严格限制为：

- `sql_query`
- `statistical_analysis`
- `report_workflow`
- `unsupported`

SQL Agent 只生成预定义业务意图对应的 SQLite 查询，执行前强制只读校验。Analysis Agent 只能调用六个白名单工具。每个节点记录开始、结束、耗时和状态。

## Evidence 校验设计

`ExecutionEvidence` 记录：指标、值、单位、来源工具、来源 SQL/表、筛选条件和支持数据。`ExecutionResult` 只有在以下条件满足时才能保持 `success`：

1. 至少有一条 evidence；
2. 每条 evidence 有 `source_tool`；
3. SQL 结果记录 `source_query`；
4. 回答中的数字能在 evidence 中找到；
5. 工具失败或空数据不能伪装成功。

只有验证通过的 success 才能生成正式报告和写入成功记忆。

## SQL 安全设计

- 仅允许 `SELECT` / `WITH`；
- 拒绝写操作、DDL、PRAGMA、ATTACH、VACUUM 等；
- 拒绝 SQL 注释和多语句；
- SQLite `mode=ro` 只读连接；
- 外层查询强制最多返回 200 行；
- 错误返回 JSON 可序列化结构；
- 记录原始 SQL 和实际包装执行 SQL。

## 安装

```powershell
conda create -n enterprise-retail-env python=3.11 -y
conda activate enterprise-retail-env
python -m pip install -r requirements.txt
```

项目不得安装 `pybaseball`、`langchain-anthropic` 或 PythonREPL 相关依赖。

## 环境变量

复制 `.env.example` 为 `.env` 并填写自己的 DashScope Key：

```text
DASHSCOPE_API_KEY=your_api_key_here
DASHSCOPE_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
QWEN_MODEL=qwen-plus
```

`.env` 已被 Git 忽略。离线工作流与测试不要求真实 Key。

## 数据下载、清洗和建库

```powershell
python scripts/download_data.py
python scripts/clean_data.py
python scripts/build_database.py
```

网络不可用时，可明确使用测试 fixture 验证代码链路：

```powershell
python scripts/download_data.py --use-fixture
```

该命令会明确打印 fixture 身份，不会冒充完整数据。

## CLI

```powershell
python cli.py "销售额最高的五个国家是什么？"
python cli.py "分析英国市场最近六个月的销售趋势"
python cli.py "对客户进行 RFM 分群"
python cli.py "分析英国市场并生成报告" --report
```

CLI 输出计划、路由、SQL、分析结果、Evidence、图表、报告路径、状态和节点 trace。

## Streamlit

```powershell
streamlit run streamlit_app.py
```

页面展示数据简介、日期范围、示例问题、计划、节点、SQL、表格、指标、图表、Evidence、结论、错误和 Word 下载。`incomplete`/`failed` 不提供正式报告下载。

## 测试

```powershell
python -m compileall app scripts tests cli.py streamlit_app.py
python -m pytest -q
```

真实 Qwen 人工 smoke：

```powershell
python scripts/smoke_test_qwen.py
```

离线测试覆盖 SQL 注入/写操作、多语句、row limit、空数据、六类分析、RFM、图表、Evidence、Supervisor 12+ 路由、报告门控、Word 生成、SQL/分析工作流、unsupported、有限 trace 和敏感配置。

## 项目截图

建议在真实数据建库后补充以下截图（当前仅为占位说明）：

- Streamlit 首页与执行计划；
- 国家销售排名结果；
- 英国趋势图；
- RFM 分群表；
- Word 报告预览。

## 已知限制

- 规则型 Supervisor 和 SQL 模板覆盖核心演示问题，不是通用 NL2SQL；
- fixture 仅用于测试，结论不代表真实 Online Retail 数据；
- 货币未进行汇率或税费标准化；
- RFM 分位数在极小数据集上只适合作为流程验证；
- Qwen 在线调用受账户、网络和服务可用性影响；
- 当前成功记忆为本地 JSONL，尚未提供企业级权限和版本治理。

## 后续优化

- 在保持 SQL AST 安全校验的前提下增加 schema-grounded Qwen NL2SQL；
- 增加数据质量监控、指标口径配置和多币种处理；
- 使用持久化 checkpoint 和审计日志；
- 增加用户权限、租户隔离和报告模板；
- 增加真实数据上的回归基准，但不宣称未经测量的准确率或性能收益。
