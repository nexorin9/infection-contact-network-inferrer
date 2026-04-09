"""
Streamlit Network Visualization Page - 接触网络可视化页面

使用 Plotly 实现交互式接触网络图，支持节点颜色区分、边粗细表示累计接触时长、
节点点击显示详细信息、时间范围筛选。
"""

import streamlit as st
from datetime import datetime
from typing import Optional

import pandas as pd

# 导入项目模块
import sys
from pathlib import Path

project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.contact_engine import detect_contacts, ContactEvent
from src.contact_network_builder import ContactNetworkBuilder
from streamlit_app.network_visualization import create_network_visualization


def init_session_state():
    """初始化 Session State"""
    if "contact_events" not in st.session_state:
        st.session_state.contact_events = None
    if "contact_network" not in st.session_state:
        st.session_state.contact_network = None
    if "network_stats" not in st.session_state:
        st.session_state.network_stats = None
    if "device_types" not in st.session_state:
        st.session_state.device_types = {}


def render_page_config():
    """渲染页面配置"""
    st.set_page_config(
        page_title="接触网络可视化",
        page_icon="🕸️",
        layout="wide",
    )


def check_data_available() -> bool:
    """检查数据是否可用"""
    return (
        st.session_state.ap_log_df is not None
        and not st.session_state.ap_log_df.empty
    )


def build_contact_network(df: pd.DataFrame, threshold_minutes: float = 30.0):
    """构建接触网络

    Args:
        df: AP日志 DataFrame
        threshold_minutes: 接触时间阈值（分钟）

    Returns:
        (ContactNetworkBuilder, list[ContactEvent], dict[str, str])
    """
    # 检测接触事件
    events = detect_contacts(df, threshold_minutes=threshold_minutes)

    # 构建网络
    builder = ContactNetworkBuilder()
    builder.build_network(events)

    # 提取设备类型
    device_types = {}
    if "device_type" in df.columns:
        for _, row in df.drop_duplicates(subset=["device_mac"]).iterrows():
            device_types[row["device_mac"]] = row["device_type"]

    return builder, events, device_types


def filter_events_by_time(
    events: list[ContactEvent],
    min_time: Optional[datetime] = None,
    max_time: Optional[datetime] = None,
) -> list[ContactEvent]:
    """按时间范围过滤接触事件

    Args:
        events: 接触事件列表
        min_time: 开始时间
        max_time: 结束时间

    Returns:
        过滤后的事件列表
    """
    if min_time is None and max_time is None:
        return events

    filtered = []
    for event in events:
        if min_time is not None and event.start_time < min_time:
            continue
        if max_time is not None and event.end_time > max_time:
            continue
        filtered.append(event)

    return filtered


def render_time_filter(events: list[ContactEvent]):
    """渲染时间范围筛选器

    Args:
        events: 接触事件列表

    Returns:
        (min_time, max_time) 元组
    """
    if not events:
        return None, None

    # 获取时间范围
    all_times = []
    for event in events:
        if event.start_time:
            all_times.append(event.start_time)
        if event.end_time:
            all_times.append(event.end_time)

    if not all_times:
        return None, None

    min_dt = min(all_times)
    max_dt = max(all_times)

    st.subheader("⏱️ 时间范围筛选")

    col1, col2 = st.columns(2)

    with col1:
        start_filter = st.slider(
            "开始时间",
            min_value=min_dt,
            max_value=max_dt,
            value=min_dt,
            format="MM/DD HH:mm",
            help="筛选在此时间之后发生的接触",
        )

    with col2:
        end_filter = st.slider(
            "结束时间",
            min_value=min_dt,
            max_value=max_dt,
            value=max_dt,
            format="MM/DD HH:mm",
            help="筛选在此时间之前发生的接触",
        )

    return start_filter, end_filter


def render_network_stats(stats):
    """渲染网络统计信息"""
    st.subheader("📊 网络统计")

    col1, col2, col3, col4 = st.columns(4)

    with col1:
        st.metric(
            label="节点数",
            value=f"{stats.num_nodes}",
            help="网络中的设备数量",
        )

    with col2:
        st.metric(
            label="边数",
            value=f"{stats.num_edges}",
            help="设备间的接触对数量",
        )

    with col3:
        st.metric(
            label="平均度数",
            value=f"{stats.avg_degree:.2f}",
            help="每个设备平均接触的设备数量",
        )

    with col4:
        st.metric(
            label="平均接触时长",
            value=f"{stats.avg_weight:.1f} min",
            help="每次接触的平均累计时长",
        )


def render_legend():
    """渲染图例"""
    st.markdown("""
    **图例说明：**
    - 🔴 红色节点：患者
    - 🔵 蓝色节点：医护人员
    - ⚫ 灰色节点：其他类型设备
    - 线条粗细：表示累计接触时长（越粗表示接触越长）
    """)


def render_filters_and_stats(events: list[ContactEvent]):
    """渲染筛选器和统计信息"""
    # 时间筛选
    start_filter, end_filter = render_time_filter(events)

    # 边权重筛选
    st.subheader("🔍 边权重筛选")
    edge_threshold = st.slider(
        "最小累计接触时长（分钟）",
        min_value=0,
        max_value=500,
        value=0,
        step=10,
        help="只显示累计接触时长大于此值的边",
    )

    return start_filter, end_filter, edge_threshold


def main():
    """主入口"""
    st.title("🕸️ 接触网络可视化")
    st.markdown("基于接触事件构建网络拓扑图，支持交互式探索")
    st.divider()

    # 检查数据
    if not check_data_available():
        st.warning("⚠️ 请先在「首页」上传AP日志文件或生成示例数据")
        return

    # 初始化session state
    init_session_state()

    # 检查是否需要重新构建网络
    threshold_minutes = st.session_state.get("threshold_minutes", 30.0)

    # 重新构建网络
    df = st.session_state.ap_log_df
    builder, events, device_types = build_contact_network(df, threshold_minutes)
    st.session_state.contact_network = builder
    st.session_state.contact_events = events
    st.session_state.device_types = device_types

    # 如果没有接触事件
    if not events:
        st.warning("⚠️ 未检测到接触事件，请检查数据或调整阈值")
        return

    # 渲染筛选器
    start_filter, end_filter, edge_threshold = render_filters_and_stats(events)

    # 过滤事件
    filtered_events = filter_events_by_time(events, start_filter, end_filter)

    # 重新构建过滤后的网络
    filtered_builder = ContactNetworkBuilder()
    filtered_builder.build_network(filtered_events)

    # 渲染统计信息
    stats = filtered_builder.get_network_stats()
    render_network_stats(stats)
    st.divider()

    # 渲染图例
    render_legend()

    # 创建网络可视化
    fig = create_network_visualization(
        filtered_builder,
        device_types,
        edge_threshold=edge_threshold,
    )

    # 渲染图表
    st.plotly_chart(fig, use_container_width=True)

    # 节点详情
    st.divider()
    st.subheader("📋 节点详情查询")

    col1, col2 = st.columns([2, 1])

    with col1:
        selected_device = st.selectbox(
            "选择设备查看详情",
            options=list(filtered_builder.graph.nodes()) if filtered_builder.graph else [],
            format_func=lambda x: f"{x[:12]}... ({st.session_state.device_types.get(x, '未知')})"[:30],
        )

    if selected_device:
        neighbors = filtered_builder.get_neighbors(selected_device)

        if neighbors:
            st.markdown(f"**{selected_device}** 的接触设备（共 {len(neighbors)} 个）：")

            # 转换为DataFrame显示
            neighbor_data = []
            for n in neighbors[:20]:  # 限制显示前20个
                neighbor_data.append({
                    "设备ID": n["neighbor"],
                    "类型": st.session_state.device_types.get(n["neighbor"], "未知"),
                    "累计时长(min)": round(n["total_duration"], 1),
                    "接触次数": n["contact_count"],
                    "接触地点": ", ".join(n["locations"][:2]),
                })

            st.dataframe(neighbor_data, use_container_width=True)
        else:
            st.info("该设备暂无接触记录")


if __name__ == "__main__":
    main()