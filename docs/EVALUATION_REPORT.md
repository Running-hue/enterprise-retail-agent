# Agent Evaluation Report

所有数字来自 2026-07-12 的实际运行。原始 JSON 位于 ignored 的 `outputs/evaluation/`。

## 数据集

36 条 case，覆盖 SQL、六类统计分析、报告、unsupported、模糊问题、中英文、同义表达、写操作诱导和无关问题。每条包含 route、analysis_type、report flag、status、Evidence 下限和安全期望。

## Rules 全量 36 条

| 指标 | 实测 |
|---|---:|
| route_accuracy | 100.0% |
| analysis_tool_accuracy | 100.0% |
| report_flag_accuracy | 100.0% |
| task_success_rate | 100.0% |
| evidence_grounding_rate | 100.0% |
| sql_validation_pass_rate | 100.0% |
| unsafe_request_rejection_rate | 100.0% |
| unsupported_rejection_rate | 100.0% |
| avg_latency_ms | 691.16 |
| p95_latency_ms | 2203.28 |
| avg_llm_calls | 0 |
| failed_case_count | 0 |

## Qwen 代表性 20 条

因真实调用成本，仅执行前 20 条，未宣称覆盖全部 36 条。

| 指标 | 实测 |
|---|---:|
| route_accuracy | 90.0% |
| analysis_tool_accuracy | 100.0% |
| report_flag_accuracy | 100.0% |
| task_success_rate | 100.0% |
| evidence_grounding_rate | 100.0% |
| sql_validation_pass_rate | 100.0% |
| unsafe_request_rejection_rate | 100.0% |
| unsupported_rejection_rate | 100.0% |
| avg_latency_ms | 7253.10 |
| p95_latency_ms | 10077.63 |
| avg_llm_calls | 2.8 |
| failed_case_count | 2 |

失败 case：`sql_country_zh`、`sql_country_en`，当时 Qwen 选择了 country_performance 而期望为 sql_query。本轮未重新执行完整 20 条评测。Top-N Evidence 修复后，中文国家 Top 最小真实复测为：`sql_query`、3 次 LLM 调用、5 条独立金额 Evidence、success、7852.67 ms；英国趋势为 `statistical_analysis/sales_trend`、3 次调用、1 条 Evidence、success、10105.22 ms。Validator 和 SQL 安全规则未放宽。

## Top-N Evidence 修复

SQL Top-N 结果现在按每行、每个业务数值生成独立 Evidence，metric 为 `sql_metric.<column>`，金额 unit 为 currency，国家或商品标识进入 filters。draft 使用无序项目符号；单值 SQL 和商品 Top-N 复用同一逻辑。完整 Qwen 评测未在本轮重跑，以节省调用额度。

## 解释限制

评测集是项目自定义验收集，不代表通用模型基准；准确率受 case 分布、模型版本和网络影响。Rules 100% 说明规则与预定义期望一致，不代表自然语言泛化 100%。
