from pathlib import Path
import sqlite3

import pandas as pd
import streamlit as st

from app.config import DATABASE_PATH
from app.graph.workflow import run_workflow
from app.tools.product_filters import PRODUCT_FILTER_DESCRIPTION
from app.ui_helpers import (
    analysis_context,
    evidence_summary,
    is_product_result,
    kpi_items,
    node_label,
    status_label,
)


st.set_page_config(page_title="企业零售智能分析", page_icon="📊", layout="wide")
st.title("📊 基于 LangGraph 的企业零售运营分析")
st.caption("使用真实 Online Retail 数据、结构化 Evidence 与严格结果门控的企业分析 Demo")

with st.sidebar:
    st.header("数据概览")
    st.write("覆盖交易、商品、客户、国家、退货与销售时间序列分析。")
    if DATABASE_PATH.exists():
        with sqlite3.connect(DATABASE_PATH) as connection:
            bounds = pd.read_sql_query(
                "SELECT MIN(invoice_date) AS start, MAX(invoice_date) AS end, COUNT(*) AS rows FROM transactions",
                connection,
            )
        st.metric("交易记录", f"{int(bounds.iloc[0]['rows']):,}")
        st.caption(f"数据期间：{bounds.iloc[0]['start']} 至 {bounds.iloc[0]['end']}")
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

query = st.text_input("请输入零售运营问题", placeholder="例如：分析商品表现")
if st.button("开始分析", type="primary", disabled=not query.strip()):
    with st.spinner("正在执行企业分析工作流…"):
        st.session_state["result"] = run_workflow(query, report_required)

state = st.session_state.get("result")
if state:
    status = state.get("execution_status", "incomplete")
    st.subheader(status_label(status))
    if status == "success":
        st.success("Evidence 校验已通过，以下结论可追溯至真实工具结果。")
    elif status == "incomplete":
        st.warning(state.get("error") or "证据不足，当前结果不能作为正式结论。")
    elif status == "unsupported" or state.get("route") == "unsupported":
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
        st.code(state.get("sql_query", ""), language="sql")
    elif route in {"statistical_analysis", "report_workflow"}:
        context = analysis_context(state)
        st.markdown("### 分析执行信息")
        c1, c2 = st.columns(2)
        c1.write("**使用的分析工具**")
        c1.write(", ".join(context["tools"]) or state.get("analysis_type", "未记录"))
        c2.write("**数据表**")
        c2.write(", ".join(context["tables"]) or "未记录")
        st.write("**参数**", context["parameters"] or "使用工具默认参数")
        st.write("**过滤条件**", context["filters"] or "无额外过滤条件")

    rows = state.get("sql_result", {}).get("rows") or state.get("analysis_result", {}).get("data") or []
    if rows:
        result_frame = pd.DataFrame(rows)
        if is_product_result(state) and {"description", "revenue"}.issubset(result_frame.columns):
            st.markdown("### 商品销售排行")
            st.caption(PRODUCT_FILTER_DESCRIPTION)
            chart_frame = result_frame.head(10).set_index("description")[["revenue"]].sort_values("revenue")
            st.bar_chart(chart_frame, horizontal=True, use_container_width=True)
        st.markdown("### 查询与分析明细")
        st.dataframe(result_frame, use_container_width=True, hide_index=True)

    st.markdown("### Evidence 摘要")
    if evidence:
        st.dataframe(pd.DataFrame(evidence_summary(evidence)), use_container_width=True, hide_index=True)
    else:
        st.caption("当前没有可展示的 Evidence。")

    for chart in state.get("chart_paths", []):
        if Path(chart).exists():
            st.image(chart, use_container_width=True)

    with st.expander("完整 Evidence、Supporting Data 与原始 JSON", expanded=False):
        st.json({"evidence": evidence, "result": state.get("result", {})})

    with st.expander("技术执行详情", expanded=False):
        st.write("**路由：**", route)
        st.write("**技术节点：**", state.get("current_step", ""))
        st.write("**执行轨迹：**")
        st.json(state.get("trace", []))

    report_path = state.get("report_path", "")
    if status == "success" and report_path and Path(report_path).exists():
        with Path(report_path).open("rb") as handle:
            st.download_button(
                "下载 Word 运营报告",
                handle,
                file_name=Path(report_path).name,
                mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
