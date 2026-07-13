# 简历与面试交付指南

## 项目名称建议

基于 LangGraph 与 Qwen 的 Evidence-Grounded 企业零售分析 Agent

## 一句话介绍

基于真实 UCI 零售数据构建 Streamlit/FastAPI/LangGraph Agent，以 Qwen 完成结构化路由、SQL/工具选择和证据约束回答，以确定性工具和双重 Validator 保证核心数字可追溯。

## 简历描述（真实结果）

- 设计 Qwen/rules 双模式 LangGraph 工作流，将模型限制在结构化路由、只读 SQL 候选、六工具白名单选择和 Evidence-grounded 表达，禁止任意 Python 执行。
- 实现只读 SQLite 安全链路与 Decimal Evidence Validator，SQL 候选逐次校验，回答中 Evidence 外数字自动降级 incomplete，报告仅对 validated success 开放。
- 构建 FastAPI/Streamlit 前后端、请求级 LLM 调用/节点耗时可观测性及安全图表/Word 下载，完成 95 项离线测试。
- 建立 36 条 Agent 评测集；rules 全量 route accuracy 100%，Qwen 实跑 20 条 route accuracy 90%、task/evidence/security 指标 100%，并公开失败案例与限制。

## 技术栈

Python 3.11、LangGraph、LangChain OpenAI/Qwen、FastAPI、Streamlit、SQLite、Pandas、NumPy、Pydantic v2、Matplotlib、python-docx、pytest、Docker Compose 配置。

## 30 秒介绍

项目是一个真实零售分析 Agent。Qwen 负责理解问题和产生结构化决策，但所有 SQL 都要过只读安全校验，业务数字由 SQLite/Pandas 工具计算，最终回答还要经过 Evidence 数字校验。系统通过 FastAPI 提供给 Streamlit，95 项离线测试通过，并有 rules 36 条和 Qwen 20 条真实评测。

## 1 分钟与 3 分钟顺序

1 分钟：业务问题→Qwen 受限职责→确定性工具→Evidence 门控→API/UI→实测指标与限制。

3 分钟：补充 UCI 数据规模、四类 route、SQL 三层安全、六工具/RFM、Grounded Finalizer 二次校验、request_id/LLM 调用遥测、评测失败案例和生产化方向。

## 架构/Qwen/Evidence/SQL/评测讲解

- 架构：Streamlit→FastAPI→LangGraph；CLI 可直调 Graph。
- Qwen：Supervisor、SQL/Tool Selection、Grounded Finalizer；Pydantic 限制枚举和参数。
- Evidence：工具生成来源和支持数据，Validator 不让模型决定可信性。
- SQL：Schema→Qwen candidate→read-only validator→mode=ro→Evidence；最多两次修复。
- 评测：36 条 JSON case；rules/qwen 同一指标；输出失败 case，不伪造全量结果。

## 当前限制

无认证/租户隔离；SQLite 非高并发；Qwen 路由有随机性和调用成本；严格数字门控可能拒绝语言上合理但格式不合规的回答；Docker 未在当前机器实际启动。

## 面试题与回答要点（20+）

1. 为什么 LangGraph？显式 State、条件边和门控。
2. Qwen 做什么？语言决策，不做业务计算/信任判定。
3. 为什么双模式？生产真实模型，测试离线可复现。
4. 缺 Key 怎么办？明确失败，不静默 rules。
5. 如何限制 route？Pydantic Literal。
6. SQL 如何安全？每个候选都过 Validator 和 mode=ro。
7. 为什么允许 SQL 重试？把安全错误反馈模型，有固定上限。
8. 如何限制工具？Literal tool_name + 参数模型 + allowlist 字典。
9. 为什么不用 PythonREPL？避免任意代码执行。
10. Evidence 是什么？数字与来源/过滤/支持数据绑定。
11. 为什么 Decimal？统一金额舍入与比较。
12. Finalizer 如何防编造？只收已验证摘要，回答再过 Validator。
13. 为什么可能 incomplete？严格证据或模型输出不合规。
14. 报告为何安全？success 门控、目录和后缀校验。
15. State 如何隔离？每个 run_workflow 新 request_id/initial State。
16. LLM 次数如何真实？调用 helper 在 invoke 前递增并记录节点。
17. 如何避免无限循环？Graph 无回边、三类固定重试上限。
18. 评测 100% 意味什么？只代表指定 case；rules 与期望一致。
19. Qwen 评测结果？20 条 route 90%，任务/Evidence/security 100%。
20. 失败案例是什么？国家 Top 路由/严格门控问题，已公开。
21. FastAPI 的职责？请求、DI、序列化、错误和下载，不复制业务。
22. Streamlit 为什么不读 DB？权限边界和前后端解耦。
23. Docker 做了什么？双服务、健康检查、volume；未实机启动。
24. 如何生产化？认证、RBAC、PostgreSQL、对象存储、审计监控、限流。

容易说错：不要声称完全消除幻觉、高并发、生产权限、全 36 条 Qwen 评测或 Docker 已启动。
