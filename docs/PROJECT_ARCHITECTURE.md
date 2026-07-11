# enterprise-retail-agent 总体架构与流程图

本文严格依据当前仓库代码，面向第一次接触 LangGraph 和数据分析 Agent 的读者。先给出三个重要结论：

1. 当前项目**没有 FastAPI、HTTP API 路由或微服务层**。`Streamlit` 与 `CLI` 都在同一 Python 进程中直接调用 `app.graph.workflow.run_workflow()`。
2. `app/llm.py` 确实提供了通过 `ChatOpenAI` 连接 Qwen 的 `get_llm()`，但当前生产工作流并没有导入或调用它。当前路由、计划和 SQL 都是确定性规则/模板，不应讲成“LLM 已负责路由或计划”。
3. 真实业务数字来自只读 SQLite 查询或六个白名单分析函数；结果只有经过 Evidence Validator 后才能保留 `success`，正式 Word 报告也只接受通过校验的结果。

## 图 1：项目总体架构图

```mermaid
flowchart TB
    subgraph ENTRY[用户入口层]
        USER[用户]
        ST[Streamlit 页面<br/>streamlit_app.py]
        CLI[命令行入口<br/>cli.py]
        NOAPI[不存在：FastAPI / 微服务 / HTTP API 层]
        USER -->|自然语言问题、是否生成报告| ST
        USER -->|query、--report| CLI
    end

    subgraph FLOW[工作流层]
        RUN[LangGraph Workflow<br/>run_workflow / build_workflow]
        STATE[EnterpriseState<br/>app/graph/state.py]
        ROUTE{条件路由<br/>sql_query / statistical_analysis<br/>report_workflow / unsupported}
        ST -->|直接函数调用| RUN
        CLI -->|直接函数调用| RUN
        RUN <-->|节点共享状态| STATE
        RUN -->|route| ROUTE
    end

    subgraph AGENT[Agent 层]
        SUP[Supervisor<br/>route_query<br/>当前为确定性关键词规则]
        SQLA[SQL Agent<br/>build_sql / run_sql_agent<br/>当前为固定业务模板]
        ANA[Analysis Agent<br/>infer_params / run_analysis_agent]
        REPA[Report Agent<br/>run_report_agent]
        ROUTE --> SUP
        SUP -->|sql_query| SQLA
        SUP -->|statistical_analysis 或 report_workflow| ANA
        SUP -->|validated success 且要求报告| REPA
    end

    subgraph TOOL[Tool 层]
        DBT[只读 SQL 工具<br/>validate_readonly_sql<br/>execute_readonly_sql]
        SIX[六个白名单统计工具<br/>趋势 / 国家 / 商品 / 退货率<br/>RFM / 异常检测]
        WORD[Word 报告工具<br/>generate_word_report]
        SQLA -->|受限 SQL| DBT
        ANA -->|analysis_type + 参数| SIX
        REPA -->|已校验 ExecutionResult| WORD
    end

    subgraph CHECK[校验层]
        EV[Evidence Validator<br/>validate_execution_result]
        NUM[Numeric Normalizer<br/>Decimal + 业务精度]
        DBT -->|SQL rows + ExecutionEvidence| EV
        SIX -->|分析 data + ExecutionEvidence| EV
        EV <-->|规范化并严格比较数值| NUM
        EV -->|只有 success 才允许| REPA
    end

    subgraph DATA[数据与产物层]
        UCI[UCI Online Retail 原始数据]
        CLEAN[清洗后的 CSV]
        DB[(SQLite retail.db)]
        CHART[生成图表<br/>outputs/charts]
        DOCX[Word 报告<br/>outputs/reports]
        DBT -->|mode=ro 读取| DB
        SIX -->|业务数字来自表数据| DB
        SIX -->|chart_paths| CHART
        WORD -->|report_path| DOCX
        UCI --> CLEAN --> DB
    end

    QWEN[Qwen 客户端工厂<br/>app/llm.py:get_llm]
    QWEN -.->|当前未接入 Supervisor、SQL Agent 或 Workflow| RUN
    EV -->|failed / incomplete 不得正式报告| STOP[Finalize：保留非成功状态]
```

### 新手解释

可以把项目理解成“两个入口、一个工作流、两条执行主路、一道证据闸门”。Streamlit 和 CLI 没有经过 Web API，而是直接把问题交给 LangGraph。Supervisor 用关键词规则选择 SQL 或统计分析；SQL Agent 只能生成少量预定义查询，Analysis Agent 只能选择六个白名单函数。工具产生数字和 Evidence，Validator 决定结果能否保持 `success`。`app/llm.py` 是已准备但未接入的 Qwen 客户端，不参与当前执行。

**真实文件与关键函数：**

- `streamlit_app.py`：直接调用 `run_workflow()` 并展示状态、KPI、表格、图表、Evidence 和下载按钮。
- `cli.py`：`main()` 调用 `run_workflow()`，输出 JSON。
- `app/graph/workflow.py`：`build_workflow()`、`run_workflow()`。
- `app/agents/supervisor.py`：`route_query()`；当前不是 LLM 路由。
- `app/agents/sql_agent.py`：`build_sql()`、`run_sql_agent()`；当前不是通用 NL2SQL。
- `app/agents/analysis_agent.py`：`infer_params()`、`run_analysis_agent()`。
- `app/tools/database_tools.py`、`analysis_tools.py`、`report_tools.py`。
- `app/validation/evidence.py`：`validate_execution_result()`；`app/validation/numeric.py`：`normalize_numeric_value()`、`format_numeric_value()`。
- `app/llm.py`：`get_llm()`，当前无工作流调用方。

## 图 2：一次用户请求的完整执行流程

```mermaid
flowchart TD
    U[用户在 Streamlit 输入问题<br/>可勾选生成 Word 报告]
    ST[Streamlit<br/>保存 run_workflow 返回的 state]
    WF[run_workflow<br/>初始化 EnterpriseState]
    SUP[Supervisor<br/>route_query 生成 route、task_plan、analysis_type]
    R{条件路由}

    U -->|user_query + report_required| ST
    ST -->|直接调用| WF
    WF -->|user_query| SUP
    SUP -->|route| R

    R -->|sql_query| SQLA[SQL Agent]
    SQLA -->|模板 SQL| SQLT[只读 SQL Tool<br/>校验 + mode=ro + 最多 200 行]
    SQLT -->|rows、sql、ExecutionEvidence| EVI[Evidence Validator]

    R -->|statistical_analysis| ANA[Analysis Agent]
    ANA -->|analysis_type + infer_params| AT[一个白名单分析 Tool]
    AT -->|data、chart_paths、ExecutionEvidence| EVI

    R -->|report_workflow| ANAR[Analysis Agent]
    ANAR -->|白名单调用| ATR[分析 Tool]
    ATR -->|data、chart_paths、ExecutionEvidence| EVR[Evidence Validator]

    R -->|unsupported| UNS[写入 incomplete、answer、error]
    UNS --> FIN[Finalize]

    EVI --> GATE{校验状态}
    EVR --> GATER{校验状态}
    GATE -->|success| FIN
    GATE -->|incomplete / failed| FIN
    GATER -->|success 且 report_required=true| REP[Report Agent]
    GATER -->|incomplete / failed：禁止报告| FIN
    REP -->|generate_word_report 成功或失败| FIN

    FIN --> MEM{execution_status == success？}
    MEM -->|是| MEMORY[写入 success-only JSONL 记忆]
    MEM -->|否| NOM[不写成功记忆]
    MEMORY --> VIEW[Streamlit 展示]
    NOM --> VIEW
    VIEW --> OUT[最终结论 + KPI + 表格 + 图表<br/>Evidence 摘要/原始 JSON + 可选报告下载]

    RULE[完成判定规则：当前流程没有 LLM Tool Calling 循环；<br/>不能把“模型停止调用工具”当作业务完成。<br/>业务完成由工具结果 + Evidence Validator 决定。]
    RULE -.-> EVI
    RULE -.-> EVR
```

### 新手解释

一次请求最先经过 Supervisor，然后只会进入四个分支之一。`sql_query` 执行只读 SQL；`statistical_analysis` 执行一个白名单分析工具；`report_workflow` 先分析并校验，成功后才生成 Word；`unsupported` 直接以 `incomplete` 收尾。无论 SQL 还是分析，数字都不能绕过 Validator。当前代码不存在 LLM Tool Calling 循环，因此“LLM 不再调用 Tool”既不是完成条件，也没有对应实现；完成依据是 `ExecutionResult` 和 Evidence 校验。只有最终 `success` 才调用 `remember_success()`。

**真实文件与关键函数：**

- `streamlit_app.py`：输入、调用和最终展示。
- `app/graph/workflow.py`：`supervisor_node()`、`sql_node()`、`analysis_node()`、`evidence_node()`、`report_node()`、`finalize_node()`、两处条件路由。
- `app/agents/sql_agent.py`：`run_sql_agent()`。
- `app/agents/analysis_agent.py`：`run_analysis_agent()`。
- `app/agents/report_agent.py`：`run_report_agent()`。
- `app/tools/memory_tools.py`：`remember_success()`。

## 图 3：数据处理与数据库流程

```mermaid
flowchart LR
    UCI[UCI Online Retail<br/>dataset id=352]
    DL[download_data.py<br/>download_online_retail]
    RAW[data/raw/online_retail.csv<br/>原始 CSV]
    CL[clean_data.py<br/>clean_retail_data]
    PROC[data/processed/online_retail_clean.csv<br/>清洗后 CSV]
    BUILD[build_database.py<br/>build_database]
    DB[(database/retail.db)]

    UCI -->|ucimlrepo fetch_ucirepo| DL
    DL -->|原始字段与交易行| RAW
    RAW -->|读取 CSV| CL
    CL -->|snake_case 字段<br/>删除无效日期、零数量、非正价格| PROC
    CL -->|quantity × unit_price| REV[line_revenue]
    CL -->|发票 C 开头或 quantity 小于 0| RET[is_return]
    CL -->|CustomerID 缺失| GUEST[customer_id = guest]
    REV --> PROC
    RET --> PROC
    GUEST --> PROC
    PROC -->|Pandas 聚合与 to_sql| BUILD
    BUILD --> DB

    subgraph TABLES[retail.db 主要表]
        T[transactions<br/>清洗后的明细、line_revenue、is_return]
        C[customers<br/>首末购买、订单数、net_revenue]
        P[products<br/>数量、订单数、net_revenue、return_lines]
        D[daily_sales<br/>排除退货后的日聚合]
        M[monthly_sales<br/>排除退货后的月聚合]
    end
    DB --> T
    DB --> C
    DB --> P
    DB --> D
    DB --> M

    IDX[transactions 索引<br/>invoice_date / customer_id / stock_code<br/>country / invoice_no]
    BUILD -->|CREATE INDEX| IDX
    IDX --> T

    RO[database_tools.py<br/>SQLite URI mode=ro<br/>仅 SELECT / WITH、最多 200 行]
    DB -->|只读访问| RO
    TOOLS[SQL Agent 与分析工具]
    RO -->|结构化 rows| TOOLS

    FIX[tests/fixtures/retail_fixture.csv]
    FIX -.->|仅显式 --use-fixture；不冒充真实 UCI| DL
```

### 新手解释

数据链路与在线问答链路是分开的。三个脚本依次负责下载、清洗和建库。清洗阶段新增 `line_revenue` 与 `is_return`，并把缺失客户 ID 标成 `guest`；建库阶段生成一张明细表和四张聚合/维度表，并给交易表的常用查询列建索引。SQL Tool 使用 SQLite `mode=ro`，同时在执行前拒绝写操作、注释、多语句和非 `SELECT/WITH` 查询。需要注意：`analysis_tools.py` 内部的 `_read()` 使用普通 `sqlite3.connect()` 读取数据，代码逻辑只执行 SELECT，但它没有使用 `database_tools.py` 的 URI `mode=ro` 连接。

**真实文件与关键函数：**

- `scripts/download_data.py`：`download_online_retail()`。
- `scripts/clean_data.py`：`snake_case()`、`clean_retail_data()`。
- `scripts/build_database.py`：`build_database()`。
- `app/tools/database_tools.py`：`_connection()`、`validate_readonly_sql()`、`execute_readonly_sql()`。
- `app/tools/analysis_tools.py`：`_read()` 及六个分析函数。
- `app/config.py`：原始 CSV、处理后 CSV、SQLite 和输出目录路径。

## 图 4：EnterpriseState 字段流转图

```mermaid
flowchart TD
    INIT[run_workflow 初始化]
    I1[user_query：用户问题<br/>messages：问题列表]
    I2[report_required：入口勾选/--report<br/>retry_count=0<br/>trace=[]<br/>database_path]
    SUP[supervisor_node<br/>读取 user_query、report_required]
    S1[写 route、task_plan、analysis_type<br/>report_required、current_step=supervisor<br/>execution_status=running]
    UNS[unsupported 时额外写<br/>execution_status=incomplete、answer、error]
    BR{route_after_supervisor<br/>读取 route}

    INIT -->|写入| I1
    INIT -->|写入| I2
    I1 --> SUP
    I2 --> SUP
    SUP -->|SupervisorDecision| S1
    SUP -->|route=unsupported| UNS
    S1 --> BR
    UNS --> FIN

    SQL[sql_node<br/>读取 user_query、database_path]
    SQLO[写 result、sql_query、sql_result<br/>current_step=sql_agent]
    ANA[analysis_node<br/>读取 user_query、analysis_type、database_path]
    ANAO[写 result、analysis_result<br/>current_step=analysis_agent]
    BR -->|sql_query| SQL
    SQL --> SQLO
    BR -->|statistical_analysis / report_workflow| ANA
    ANA --> ANAO

    PARAM[analysis_params<br/>仅在 EnterpriseState 声明<br/>当前 workflow 没有节点写入或读取]
    RETRY[retry_count<br/>仅初始化为 0<br/>当前节点不再读取或更新]
    ANA -.->|参数由 infer_params 临时计算<br/>未写回 state| PARAM
    I2 -.-> RETRY

    EV[evidence_node<br/>读取 result]
    EVO[写 evidence、execution_status、answer<br/>chart_paths、error<br/>current_step=evidence_validator<br/>并覆盖规范化后的 result]
    SQLO -->|result| EV
    ANAO -->|result| EV
    EV --> EVO

    RAR{route_after_evidence<br/>读取 report_required、execution_status}
    EVO --> RAR
    REP[report_node<br/>读取 user_query、result]
    REPO[写 result、execution_status、report_path<br/>error、current_step=report_agent]
    RAR -->|success 且要求报告| REP
    REP --> REPO

    FIN[finalize_node<br/>读取 result；兜底读取 status/answer/error]
    FINO[写 execution_status、answer<br/>current_step=finalize]
    RAR -->|无需报告或非 success| FIN
    REPO --> FIN
    FIN --> FINO

    MEM{execution_status == success}
    FINO --> MEM
    MEM -->|是：读取 user_query + result| SAVE[remember_success<br/>写 success_memory.jsonl]
    MEM -->|否| END[结束，不写成功记忆]

    TRACE[_tracked 包装每个节点<br/>向 trace 追加 node、ended_at、duration_ms、status]
    TRACE -.-> SUP
    TRACE -.-> SQL
    TRACE -.-> ANA
    TRACE -.-> EV
    TRACE -.-> REP
    TRACE -.-> FIN

    UI[Streamlit / CLI 读取最终 State]
    FINO -->|task_plan、sql_query/sql_result、analysis_result<br/>evidence、status、chart_paths、report_path、error、trace| UI
```

### 新手解释

`EnterpriseState` 是所有节点共同传递的一本“工作记录”。入口先写问题、报告开关、数据库路径和初始 trace；Supervisor 写路由与计划；SQL/Analysis 节点把工具返回值放到统一的 `result`，同时保存便于前端展示的 SQL 或分析数据；Evidence 节点校验 `result` 并展开成 `evidence`、`answer`、`chart_paths` 等字段；Report 节点只在门控允许时写 `report_path`；Finalize 决定是否写成功记忆。两个容易误读的字段是 `analysis_params` 和 `retry_count`：它们虽然定义在 State 中，但当前前者从未被工作流写入，后者只初始化为 0，没有参与循环或重试控制。

**真实文件与关键函数：**

- `app/graph/state.py`：`EnterpriseState` 字段声明。
- `app/graph/workflow.py`：所有节点函数、`_tracked()`、条件路由及 `run_workflow()`。
- `app/agents/analysis_agent.py`：`infer_params()` 仅返回局部参数，没有写入 State。
- `app/tools/memory_tools.py`：只保存成功结果。
- `streamlit_app.py`、`cli.py`：消费最终 State。

## 当前实现中不存在或容易误讲的组件

- **FastAPI：不存在。** 没有 FastAPI app、路由、ASGI 入口或相关依赖调用。
- **微服务：不存在。** 当前是一个本地 Python 应用和 SQLite 数据库。
- **LLM 路由/计划：当前不存在。** `route_query()` 使用关键词 `if/elif`，`task_plan` 是固定字符串列表。
- **通用 LLM NL2SQL：当前不存在。** `build_sql()` 根据少量关键词选择固定 SQL 模板。
- **LLM Tool Calling 执行循环：不存在。** Analysis Agent 直接从 `ANALYSIS_TOOLS` 字典选择一个 Python 函数。
- **数据库服务：不存在。** 使用本地文件型 SQLite，而不是独立数据库服务器。

## 代码与 README 的不一致或需要更精确表述之处

1. README 技术栈把 Qwen 写成“可选在线增强”，这一点与 `app/llm.py` 的存在一致；但当前工作流没有调用 `get_llm()`，演示主链路实际完全是确定性规则。若口述时说“LLM 负责路由或计划”，会与代码不符。
2. README 表述“每个节点记录开始、结束、耗时和状态”。实际 `_tracked()` 会打印 `NODE_START/NODE_END`，但 State 的 `trace` 只持久化 `ended_at`、`duration_ms`、`status` 和 `node`，没有 `started_at` 字段。
3. README 强调 SQLite `mode=ro`，这对 `database_tools.py` 的 SQL Tool 成立；六个统计分析工具通过自己的 `_read()` 使用普通 SQLite 连接，虽然只执行代码内置 SELECT，但连接本身不是 URI `mode=ro`。
4. README/部分源码中的中文在当前文件内容中可见乱码字符，影响新手阅读和界面文案理解；本文依据函数结构和英文标识进行分析，没有把乱码猜测成新组件。
5. `EnterpriseState` 声明了 `analysis_params`，Streamlit 也有展示参数的辅助逻辑，但工作流当前没有把 `infer_params()` 的返回值写入该字段。

## 我应该如何讲解这个项目：3 分钟口述顺序

**第 0:00—0:30：先讲业务目标与边界。** 这是一个零售运营分析 Demo，回答国家销售、趋势、商品、退货、RFM 和异常问题。它不是 FastAPI 微服务，也不允许模型任意执行代码；入口只有 Streamlit 和 CLI。

**第 0:30—1:10：讲 LangGraph 主流程。** 两个入口都直接调用 `run_workflow()`。Supervisor 用确定性规则把问题分到 SQL、统计分析、报告或不支持四类。SQL Agent 使用受限模板，Analysis Agent 只能调用六个白名单工具。

**第 1:10—1:45：讲最有价值的 Evidence 门控。** 工具不能只返回一句自然语言，而要返回 `ExecutionResult` 和 `ExecutionEvidence`。Validator 检查来源、SQL、数字是否可追溯，并用 Decimal 统一金额、数量、百分比精度。只有 `success` 才能生成正式报告和写成功记忆。

**第 1:45—2:20：讲数据工程链路。** UCI 数据经过下载、清洗、建库三个脚本，生成 `line_revenue`、`is_return`，把缺失客户标为 `guest`，最后落到 SQLite 的五张表和交易索引中。业务数字来自这些表，而不是由语言模型编造。

**第 2:20—2:45：讲前端结果。** Streamlit 展示计划、阶段、KPI、SQL 或分析工具信息、表格、图表、Evidence 摘要，并在报告成功生成后提供 Word 下载。CLI 输出同一 State 的 JSON，便于自动化验证。

**第 2:45—3:00：诚实讲当前限制。** `app/llm.py` 已准备 Qwen 客户端，但尚未接入工作流；当前不是通用 NL2SQL，也没有 FastAPI。项目的核心亮点不是“模型无所不能”，而是“工具范围受控、数字有证据、失败不会伪装成功”。
