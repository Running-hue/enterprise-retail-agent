from io import BytesIO

import pandas as pd
import streamlit as st

from app.client.backend_client import BackendClient, BackendClientError
from app.tools.product_filters import PRODUCT_FILTER_DESCRIPTION
from app.ui_helpers import analysis_context, evidence_summary, is_product_result, kpi_items, node_label, status_label


st.set_page_config(page_title="企业零售智能分析", page_icon="📊", layout="wide")
st.title("📊 基于 LangGraph 的企业零售运营分析")
st.caption("Streamlit → FastAPI → LangGraph，以真实数据、结构化 Evidence 和严格门控生成结论")

client = BackendClient()
metadata: dict = {}
backend_error = ""
try:
    metadata = client.get_metadata()
except BackendClientError as exc:
    backend_error = str(exc)

with st.sidebar:
    st.header("数据概览")
    st.write("覆盖交易、商品、客户、国家、退货与销售时间序列分析。")
    if metadata.get("database_ready"):
        st.metric("交易记录", f"{metadata['transaction_count']:,}")
        st.caption(f"数据期间：{metadata['date_start']} 至 {metadata['date_end']}")
        st.caption(f"国家 {metadata['country_count']} · 客户 {metadata['customer_count']} · 商品 {metadata['product_count']}")
    elif backend_error:
        st.warning(backend_error)
    st.markdown("**示例问题**")
    st.markdown(
        "- 销售额最高的五个国家是什么？\n"
        "- 分析英国最近六个月的销售趋势\n"
        "- 对客户进行 RFM 分群\n"
        "- 分析商品表现\n"
        "- 找出销售异常日期"
    )
    report_required = st.checkbox("生成 Word 运营报告")
    if st.button("清空分析结果", use_container_width=True):
        st.session_state.clear()
        st.rerun()

if backend_error:
    st.error("后端服务未启动，请先运行 FastAPI 服务。")

query = st.text_input("请输入零售运营问题", placeholder="例如：分析商品表现")
if st.button("开始分析", type="primary", disabled=not query.strip() or bool(backend_error)):
    with st.spinner("正在通过后端执行企业分析工作流…"):
        try:
            st.session_state["result"] = client.analyze(query, report_required)
        except BackendClientError as exc:
            st.error(str(exc))

state = st.session_state.get("result")
if state:
    status = state.get("status", "incomplete")
    state["execution_status"] = status
    state["sql_query"] = state.get("sql", "")
    state["analysis_result"] = {"data": state.get("result_data", [])}
    state["trace"] = state.get("execution_trace", [])
    state["current_step"] = state["trace"][-1].get("node", "") if state["trace"] else ""
    state["error"] = "; ".join(state.get("errors", []))

    st.subheader(status_label(status))
    if status == "success":
        st.success("Evidence 校验已通过，以下结论可追溯至真实工具结果。")
    elif status == "incomplete":
        st.warning(state.get("error") or "证据不足，当前结果不能作为正式结论。")
    elif status == "unsupported":
        st.info(state.get("error") or "当前问题暂不在支持的分析范围内。")
    else:
        st.error(state.get("error") or "分析执行失败，请查看执行详情。")

    st.markdown("### 最终结论")
    st.write(state.get("answer") or "尚未形成可验证结论。")
    evidence = state.get("evidence", [])
    kpis = kpi_items(evidence)
    if kpis:
        st.markdown("### 核心指标")
        columns = st.columns(min(3, len(kpis)))
        for index, item in enumerate(kpis):
            columns[index % len(columns)].metric(item["label"], item["value"], item["unit"] or None)

    left, right = st.columns(2)
    with left:
        st.markdown("### 执行计划")
        for index, step in enumerate(state.get("task_plan", []), start=1):
            st.write(f"{index}. {step}")
    with right:
        st.markdown("### 当前阶段")
        st.info(node_label(state.get("current_step", "")))

    route = state.get("route")
    if route == "sql_query":
        st.markdown("### 实际 SQL")
        st.code(state.get("sql", ""), language="sql")
    elif route in {"statistical_analysis", "report_workflow"}:
        context = analysis_context(state)
        st.markdown("### 分析执行信息")
        c1, c2 = st.columns(2)
        c1.write("**使用的分析工具**"); c1.write(", ".join(context["tools"]) or "未记录")
        c2.write("**数据表**"); c2.write(", ".join(context["tables"]) or "未记录")
        st.write("**参数**", context["parameters"] or "使用工具默认参数")
        st.write("**过滤条件**", context["filters"] or "无额外过滤条件")

    rows = state.get("result_data", [])
    if rows:
        result_frame = pd.DataFrame(rows)
        if is_product_result(state) and {"description", "revenue"}.issubset(result_frame.columns):
            st.markdown("### 商品销售排行")
            st.caption(PRODUCT_FILTER_DESCRIPTION)
            st.bar_chart(result_frame.head(10).set_index("description")[["revenue"]].sort_values("revenue"), horizontal=True, use_container_width=True)
        st.markdown("### 查询与分析明细")
        st.dataframe(result_frame, use_container_width=True, hide_index=True)

    st.markdown("### Evidence 摘要")
    if evidence:
        st.dataframe(pd.DataFrame(evidence_summary(evidence)), use_container_width=True, hide_index=True)
    else:
        st.caption("当前没有可展示的 Evidence。")

    for chart_url in state.get("chart_urls", []):
        try:
            st.image(BytesIO(client.download(chart_url)), use_container_width=True)
        except BackendClientError as exc:
            st.warning(f"图表加载失败：{exc}")

    with st.expander("完整 Evidence 与 Supporting Data", expanded=False):
        st.json({"evidence": evidence})
    with st.expander("技术执行详情", expanded=False):
        st.write("**请求 ID：**", state.get("request_id", ""))
        st.write("**Agent 模式：**", state.get("agent_mode", ""))
        st.write("**模型名称：**", state.get("model_name", "") or "规则模式")
        st.write("**LLM 调用次数：**", state.get("llm_call_count", 0))
        st.write("**LLM 调用节点：**", state.get("llm_nodes", []))
        st.write("**总耗时（ms）：**", state.get("total_duration_ms", 0))
        st.write("**节点耗时：**")
        st.dataframe(pd.DataFrame(state.get("node_timings", [])), use_container_width=True, hide_index=True)
        st.write("**路由：**", route)
        st.write("**技术节点：**", state.get("current_step", ""))
        st.json(state.get("execution_trace", []))

    report_url = state.get("report_url")
    if status == "success" and report_url:
        try:
            report_bytes = client.download(report_url)
            st.download_button("下载 Word 运营报告", report_bytes, file_name=report_url.rsplit("/", 1)[-1], mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document")
        except BackendClientError as exc:
            st.warning(f"报告加载失败：{exc}")
