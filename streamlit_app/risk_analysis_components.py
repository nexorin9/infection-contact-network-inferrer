"""
Risk Analysis Components - 风险分析组件

包含风险阈值配置面板、高风险接触对表格、患者-医护接触统计等组件。
"""

from typing import TYPE_CHECKING

import pandas as pd
import plotly.express as px
import streamlit as st

if TYPE_CHECKING:
    from src.risk_detector import RiskDetector, RiskThresholds
    from src.contact_engine import ContactEvent


def render_threshold_config_panel() -> "RiskThresholds":
    """渲染风险阈值配置面板

    Returns:
        配置好的 RiskThresholds 对象
    """
    from src.risk_detector import RiskThresholds

    st.subheader("⚙️ 风险阈值配置")

    with st.expander("点击展开/收起阈值配置", expanded=True):
        col1, col2, col3 = st.columns(3)

        with col1:
            st.markdown("**累计接触时长阈值（分钟）**")
            low_duration = st.number_input(
                "LOW 阈值",
                min_value=0.0,
                max_value=1440.0,
                value=st.session_state.risk_thresholds.total_duration_low,
                step=10.0,
                help="累计接触时长超过此值触发 LOW 风险",
            )
            med_duration = st.number_input(
                "MEDIUM 阈值",
                min_value=low_duration,
                max_value=1440.0,
                value=st.session_state.risk_thresholds.total_duration_medium,
                step=10.0,
                help="累计接触时长超过此值触发 MEDIUM 风险",
            )
            high_duration = st.number_input(
                "HIGH 阈值",
                min_value=med_duration,
                max_value=1440.0,
                value=st.session_state.risk_thresholds.total_duration_high,
                step=10.0,
                help="累计接触时长超过此值触发 HIGH 风险",
            )
            crit_duration = st.number_input(
                "CRITICAL 阈值",
                min_value=high_duration,
                max_value=1440.0,
                value=st.session_state.risk_thresholds.total_duration_critical,
                step=10.0,
                help="累计接触时长超过此值触发 CRITICAL 风险",
            )

        with col2:
            st.markdown("**接触次数阈值**")
            low_count = st.number_input(
                "LOW 阈值",
                min_value=0,
                max_value=200,
                value=st.session_state.risk_thresholds.contact_count_low,
                step=1,
                help="接触次数超过此值触发 LOW 风险",
            )
            med_count = st.number_input(
                "MEDIUM 阈值",
                min_value=low_count,
                max_value=200,
                value=st.session_state.risk_thresholds.contact_count_medium,
                step=1,
                help="接触次数超过此值触发 MEDIUM 风险",
            )
            high_count = st.number_input(
                "HIGH 阈值",
                min_value=med_count,
                max_value=200,
                value=st.session_state.risk_thresholds.contact_count_high,
                step=1,
                help="接触次数超过此值触发 HIGH 风险",
            )
            crit_count = st.number_input(
                "CRITICAL 阈值",
                min_value=high_count,
                max_value=200,
                value=st.session_state.risk_thresholds.contact_count_critical,
                step=1,
                help="接触次数超过此值触发 CRITICAL 风险",
            )

        with col3:
            st.markdown("**单次接触时长阈值（分钟）**")
            low_single = st.number_input(
                "LOW 阈值",
                min_value=0.0,
                max_value=480.0,
                value=st.session_state.risk_thresholds.single_duration_low,
                step=5.0,
                help="单次接触时长超过此值触发 LOW 风险",
            )
            med_single = st.number_input(
                "MEDIUM 阈值",
                min_value=low_single,
                max_value=480.0,
                value=st.session_state.risk_thresholds.single_duration_medium,
                step=5.0,
                help="单次接触时长超过此值触发 MEDIUM 风险",
            )
            high_single = st.number_input(
                "HIGH 阈值",
                min_value=med_single,
                max_value=480.0,
                value=st.session_state.risk_thresholds.single_duration_high,
                step=5.0,
                help="单次接触时长超过此值触发 HIGH 风险",
            )
            crit_single = st.number_input(
                "CRITICAL 阈值",
                min_value=high_single,
                max_value=480.0,
                value=st.session_state.risk_thresholds.single_duration_critical,
                step=5.0,
                help="单次接触时长超过此值触发 CRITICAL 风险",
            )

        st.divider()

        col_ps, col_btn = st.columns([3, 1])
        with col_ps:
            multiplier = st.slider(
                "患者-医护接触乘数",
                min_value=1.0,
                max_value=5.0,
                value=st.session_state.risk_thresholds.patient_staff_multiplier,
                step=0.1,
                help="患者与医护人员之间的接触风险评分将乘以此值",
            )

        with col_btn:
            st.write("")
            st.write("")
            if st.button("✅ 应用阈值", use_container_width=True):
                thresholds = RiskThresholds(
                    total_duration_low=low_duration,
                    total_duration_medium=med_duration,
                    total_duration_high=high_duration,
                    total_duration_critical=crit_duration,
                    contact_count_low=low_count,
                    contact_count_medium=med_count,
                    contact_count_high=high_count,
                    contact_count_critical=crit_count,
                    single_duration_low=low_single,
                    single_duration_medium=med_single,
                    single_duration_high=high_single,
                    single_duration_critical=crit_single,
                    patient_staff_multiplier=multiplier,
                )
                st.session_state.risk_thresholds = thresholds
                st.session_state.risk_detector = None  # 强制重建
                st.success("阈值已更新！")
                st.rerun()

        with st.expander("恢复默认阈值"):
            if st.button("🔄 恢复默认阈值"):
                st.session_state.risk_thresholds = RiskThresholds()
                st.session_state.risk_detector = None
                st.rerun()

    return st.session_state.risk_thresholds


def render_risk_summary_cards(summary: dict):
    """渲染风险统计卡片

    Args:
        summary: 风险统计摘要
    """
    st.subheader("📊 风险统计概览")

    col1, col2, col3, col4, col5 = st.columns(5)

    with col1:
        st.metric(
            label="总接触对",
            value=f"{summary.get('total_pairs', 0)}",
            help="网络中的总接触对数量",
        )

    with col2:
        st.metric(
            label="低风险",
            value=f"{summary.get('low_risk', 0)}",
            delta_color="off",
        )

    with col3:
        st.metric(
            label="中风险",
            value=f"{summary.get('medium_risk', 0)}",
            delta_color="off",
        )

    with col4:
        st.metric(
            label="高风险",
            value=f"{summary.get('high_risk', 0)}",
            delta_color="off",
        )

    with col5:
        st.metric(
            label="极高风险",
            value=f"{summary.get('critical_risk', 0)}",
            delta_color="off",
        )


def render_patient_staff_stats(detector: "RiskDetector"):
    """渲染患者-医护接触统计

    Args:
        detector: RiskDetector 实例
    """
    from src.risk_detector import RiskLevel

    st.subheader("👨‍⚕️ 患者-医护接触统计")

    patient_staff_pairs = detector.get_patient_staff_contacts()

    col1, col2, col3 = st.columns(3)

    with col1:
        st.metric(
            label="患者-医护接触对数",
            value=f"{len(patient_staff_pairs)}",
            help="患者与医护人员之间的接触对数量",
        )

    total_ps_duration = sum(p.total_duration_minutes for p in patient_staff_pairs)
    with col2:
        st.metric(
            label="累计接触总时长",
            value=f"{total_ps_duration:.0f} min",
            help="患者-医护累计接触总时长（分钟）",
        )

    avg_ps_duration = total_ps_duration / len(patient_staff_pairs) if patient_staff_pairs else 0
    with col3:
        st.metric(
            label="平均接触时长",
            value=f"{avg_ps_duration:.1f} min",
            help="患者-医护每次接触平均时长（分钟）",
        )

    # 患者-医护高风险接触对
    high_ps_pairs = [p for p in patient_staff_pairs if p.risk_level in [RiskLevel.HIGH, RiskLevel.CRITICAL]]
    if high_ps_pairs:
        st.warning(f"⚠️ 发现 {len(high_ps_pairs)} 对高风险患者-医护接触，请重点关注！")


def render_high_risk_table(pairs: list):
    """渲染高风险接触对表格

    Args:
        pairs: RiskPair 列表
    """
    from src.risk_detector import RiskLevel

    st.subheader("🚨 高风险接触对清单")

    # 搜索框
    search_col, level_col = st.columns([2, 1])

    with search_col:
        search_term = st.text_input(
            "🔍 搜索设备ID",
            placeholder="输入设备MAC或ID进行搜索",
            help="输入设备ID过滤显示相关接触对",
        )

    with level_col:
        min_level = st.selectbox(
            "最低风险等级",
            options=[RiskLevel.LOW, RiskLevel.MEDIUM, RiskLevel.HIGH, RiskLevel.CRITICAL],
            format_func=lambda x: {
                RiskLevel.LOW: "全部（LOW及以上）",
                RiskLevel.MEDIUM: "MEDIUM及以上",
                RiskLevel.HIGH: "HIGH及以上",
                RiskLevel.CRITICAL: "仅CRITICAL",
            }[x],
            index=1,
        )

    # 过滤
    filtered_pairs = []
    for p in pairs:
        if p.risk_level.value < min_level.value:
            continue
        if search_term:
            if search_term.lower() not in p.device_a.lower() and search_term.lower() not in p.device_b.lower():
                continue
        filtered_pairs.append(p)

    st.markdown(f"共找到 **{len(filtered_pairs)}** 个符合条件的接触对")

    if not filtered_pairs:
        st.info("未找到符合条件的接触对")
        return

    # 转换为 DataFrame
    data = []
    for p in filtered_pairs:
        level_emoji = {
            RiskLevel.LOW: "🟢",
            RiskLevel.MEDIUM: "🟡",
            RiskLevel.HIGH: "🟠",
            RiskLevel.CRITICAL: "🔴",
        }.get(p.risk_level, "⚪")

        data.append({
            "风险等级": level_emoji,
            "设备A": p.device_a[:16] + "..." if len(p.device_a) > 16 else p.device_a,
            "设备B": p.device_b[:16] + "..." if len(p.device_b) > 16 else p.device_b,
            "累计时长(min)": round(p.total_duration_minutes, 1),
            "接触次数": p.contact_count,
            "单次最长(min)": round(p.max_single_duration_minutes, 1),
            "患者-医护": "✅" if p.is_patient_staff else "",
            "风险评分": round(p.risk_score, 1),
            "接触地点": ", ".join(p.locations[:2]),
            "_device_a_full": p.device_a,
            "_device_b_full": p.device_b,
            "_risk_level": p.risk_level.value,
        })

    df = pd.DataFrame(data)

    # 排序选项
    sort_col, _ = st.columns([1, 3])
    with sort_col:
        sort_by = st.selectbox(
            "排序方式",
            options=["风险评分", "累计时长", "接触次数", "单次最长"],
            index=0,
        )

    sort_key = {
        "风险评分": "风险评分",
        "累计时长": "累计时长(min)",
        "接触次数": "接触次数",
        "单次最长": "单次最长(min)",
    }[sort_by]

    df = df.sort_values(sort_key, ascending=False)

    # 显示表格
    display_cols = [
        "风险等级", "设备A", "设备B", "累计时长(min)",
        "接触次数", "单次最长(min)", "患者-医护", "风险评分", "接触地点"
    ]
    st.dataframe(
        df[display_cols],
        use_container_width=True,
        hide_index=True,
    )

    # 导出按钮
    if st.button("📥 导出当前列表为CSV"):
        export_df = df[display_cols].copy()
        csv = export_df.to_csv(index=False).encode("utf-8-sig")
        st.download_button(
            label="点击下载",
            data=csv,
            file_name="high_risk_pairs.csv",
            mime="text/csv",
        )


def render_risk_trend_timeline(events: list["ContactEvent"]):
    """渲染风险趋势时间线（按天统计高风险接触次数）

    Args:
        events: 接触事件列表
    """
    st.subheader("📈 风险趋势时间线")

    if not events:
        st.info("暂无接触事件数据")
        return

    # 按天统计接触事件数量
    daily_counts = {}
    for event in events:
        if event.start_time:
            day_key = event.start_time.strftime("%Y-%m-%d")
            if day_key not in daily_counts:
                daily_counts[day_key] = {"date": day_key, "count": 0, "duration": 0.0}
            daily_counts[day_key]["count"] += 1
            daily_counts[day_key]["duration"] += event.duration_minutes

    if not daily_counts:
        st.info("无法解析接触事件时间")
        return

    # 转为 DataFrame
    timeline_data = list(daily_counts.values())
    timeline_df = pd.DataFrame(timeline_data)
    timeline_df["date"] = pd.to_datetime(timeline_df["date"])
    timeline_df = timeline_df.sort_values("date")

    # 创建图表
    col1, col2 = st.columns([2, 1])

    with col1:
        fig = px.line(
            timeline_df,
            x="date",
            y="count",
            title="每日接触事件数量",
            labels={"count": "接触次数", "date": "日期"},
            markers=True,
        )
        fig.update_layout(
            height=300,
            showlegend=False,
            xaxis_title="日期",
            yaxis_title="接触次数",
        )
        st.plotly_chart(fig, use_container_width=True)

    with col2:
        # 统计摘要
        total_events = len(events)
        total_days = len(timeline_df)
        avg_per_day = total_events / total_days if total_days > 0 else 0
        max_day = timeline_df.loc[timeline_df["count"].idxmax()] if not timeline_df.empty else None

        st.markdown("**趋势摘要**")
        st.write(f"- 接触事件总数：{total_events}")
        st.write(f"- 覆盖天数：{total_days}")
        st.write(f"- 日均接触：{avg_per_day:.1f} 次")
        if max_day is not None:
            st.write(f"- 峰值日期：{max_day['date'].strftime('%Y-%m-%d')}")
            st.write(f"- 峰值次数：{int(max_day['count'])} 次")

    # 累计接触时长趋势
    fig2 = px.area(
        timeline_df,
        x="date",
        y="duration",
        title="每日累计接触时长",
        labels={"duration": "累计时长(分钟)", "date": "日期"},
    )
    fig2.update_layout(height=250, showlegend=False)
    st.plotly_chart(fig2, use_container_width=True)