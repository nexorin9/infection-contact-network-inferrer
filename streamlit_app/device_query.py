"""
Streamlit Device Query Page - 单设备查询页面

实现设备MAC/ID输入查询、接触网络子图可视化、接触详情列表、报告导出。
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

from src.contact_engine import detect_contacts
from src.contact_network_builder import ContactNetworkBuilder
from streamlit_app.device_query_viz import (
    create_subgraph_visualization,
    generate_device_csv_export,
    generate_device_json_export,
    generate_device_html_export,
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
        (ContactNetworkBuilder, list, dict)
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


def get_device_contact_events(
    builder: ContactNetworkBuilder,
    events: list,
    device: str
) -> list:
    """获取指定设备的所有接触事件

    Args:
        builder: ContactNetworkBuilder 实例
        events: 接触事件列表
        device: 设备ID

    Returns:
        该设备的接触事件列表
    """
    device_events = []
    for event in events:
        if event.device_a == device or event.device_b == device:
            device_events.append(event)
    # 按开始时间排序
    device_events.sort(key=lambda e: e.start_time if e.start_time else datetime.min)
    return device_events


def render_device_input() -> Optional[str]:
    """渲染设备ID输入框

    Returns:
        输入的设备ID或None
    """
    st.subheader("🔍 设备查询")

    col1, col2 = st.columns([3, 1])

    with col1:
        device_input = st.text_input(
            "输入设备MAC或ID",
            placeholder="请输入要查询的设备MAC地址或ID",
            help="输入设备MAC地址（如 AA:BB:CC:DD:EE:FF）或设备ID",
        )

    with col2:
        st.write("")
        st.write("")
        # 获取所有设备列表供选择
        all_devices = []
        if st.session_state.get("contact_network") is not None:
            graph = st.session_state.contact_network.graph
            if graph is not None:
                all_devices = list(graph.nodes())

        if all_devices:
            selected = st.selectbox(
                "或选择设备",
                options=[""] + all_devices[:50],  # 限制显示前50个
                format_func=lambda x: x[:20] + "..." if len(x) > 20 else x,
            )
            if selected and not device_input:
                device_input = selected

    return device_input if device_input else None


def render_device_stats(device: str, neighbors: list, device_types: dict):
    """渲染设备统计信息

    Args:
        device: 设备ID
        neighbors: 邻居设备列表
        device_types: 设备类型映射
    """
    st.subheader(f"📊 {device[:16]}... 统计信息")

    col1, col2, col3, col4 = st.columns(4)

    with col1:
        device_type = device_types.get(device, "未知")
        type_label = {"patient": "患者", "staff": "医护", "other": "其他"}.get(
            device_type, "未知"
        )
        st.metric(
            label="设备类型",
            value=type_label,
        )

    with col2:
        st.metric(
            label="接触设备数",
            value=f"{len(neighbors)}",
        )

    with col3:
        total_duration = sum(n["total_duration"] for n in neighbors)
        st.metric(
            label="累计接触时长",
            value=f"{total_duration:.1f} min",
        )

    with col4:
        total_contacts = sum(n["contact_count"] for n in neighbors)
        avg_duration = total_duration / total_contacts if total_contacts > 0 else 0
        st.metric(
            label="平均接触时长",
            value=f"{avg_duration:.1f} min",
        )


def render_contact_details(
    device: str,
    neighbors: list,
    device_types: dict,
    events: list,
):
    """渲染接触详情列表

    Args:
        device: 设备ID
        neighbors: 邻居设备列表
        device_types: 设备类型映射
        events: 接触事件列表
    """
    st.subheader("📋 接触详情列表")

    if not neighbors:
        st.info("该设备暂无接触记录")
        return

    # 过滤该设备的接触事件
    device_events = get_device_contact_events(
        st.session_state.contact_network,
        events,
        device
    )

    # 创建接触详情表格
    contact_data = []
    for event in device_events:
        other_device = event.device_b if event.device_a == device else event.device_a
        contact_data.append({
            "时间": event.start_time.strftime("%Y-%m-%d %H:%M") if event.start_time else "",
            "地点": event.location,
            "对方设备": other_device[:16] + "..." if len(other_device) > 16 else other_device,
            "对方类型": device_types.get(other_device, "未知"),
            "接触时长(min)": round(event.duration_minutes, 1),
            "AP": event.ap_mac[:12] + "..." if len(event.ap_mac) > 12 else event.ap_mac,
        })

    if contact_data:
        df = pd.DataFrame(contact_data)
        st.dataframe(df, use_container_width=True, hide_index=True)

        # 导出按钮
        csv = df.to_csv(index=False).encode("utf-8-sig")
        st.download_button(
            label="📥 导出接触明细为CSV",
            data=csv,
            file_name=f"device_contact_details_{device[:8]}.csv",
            mime="text/csv",
        )


def render_neighbor_summary(device: str, neighbors: list, device_types: dict):
    """渲染邻居设备汇总

    Args:
        device: 设备ID
        neighbors: 邻居设备列表
        device_types: 设备类型映射
    """
    st.subheader("👥 接触设备汇总")

    if not neighbors:
        st.info("该设备暂无接触设备")
        return

    # 创建邻居汇总表格
    neighbor_data = []
    for n in neighbors:
        neighbor_type = device_types.get(n["neighbor"], "未知")
        type_label = {"patient": "患者", "staff": "医护", "other": "其他"}.get(
            neighbor_type, "未知"
        )
        neighbor_data.append({
            "设备ID": n["neighbor"][:20] + "..." if len(n["neighbor"]) > 20 else n["neighbor"],
            "类型": type_label,
            "接触次数": n["contact_count"],
            "累计时长(min)": round(n["total_duration"], 1),
            "接触地点": ", ".join(n["locations"][:2]),
            "_neighbor_full": n["neighbor"],
        })

    df = pd.DataFrame(neighbor_data)
    df = df.sort_values("累计时长(min)", ascending=False)

    display_cols = ["设备ID", "类型", "接触次数", "累计时长(min)", "接触地点"]
    st.dataframe(
        df[display_cols].head(50),  # 最多显示50个
        use_container_width=True,
        hide_index=True,
    )


def render_report_export(device: str, events: list, neighbors: list):
    """渲染报告导出功能

    Args:
        device: 设备ID
        events: 接触事件列表
        neighbors: 邻居设备列表
    """
    st.divider()
    st.subheader("📄 导出接触报告")

    # 获取该设备的接触事件
    device_events = get_device_contact_events(
        st.session_state.contact_network,
        events,
        device
    )

    col1, col2, col3 = st.columns(3)

    # CSV导出
    with col1:
        csv_data = generate_device_csv_export(device_events, device)
        if csv_data:
            st.download_button(
                label="📊 导出CSV",
                data=csv_data,
                file_name=f"contact_events_{device[:8]}.csv",
                mime="text/csv",
            )
        else:
            st.button("📊 导出CSV", disabled=True)

    # JSON导出
    with col2:
        json_data = generate_device_json_export(
            device_events, device, neighbors,
            st.session_state.device_types
        )
        if json_data:
            st.download_button(
                label="📋 导出JSON",
                data=json_data,
                file_name=f"device_report_{device[:8]}.json",
                mime="application/json",
            )
        else:
            st.button("📋 导出JSON", disabled=True)

    # HTML导出
    with col3:
        html_data = generate_device_html_export(
            device_events, device, st.session_state.device_types
        )
        if html_data:
            st.download_button(
                label="🌐 导出HTML",
                data=html_data,
                file_name=f"device_report_{device[:8]}.html",
                mime="text/html",
            )
        else:
            st.button("🌐 导出HTML", disabled=True)


def main():
    """主入口"""
    st.title("🔎 单设备查询")
    st.markdown("输入设备MAC或ID，查询该设备的接触网络和详细信息")
    st.divider()

    # 检查数据
    if not check_data_available():
        st.warning("⚠️ 请先在「首页」上传AP日志文件或生成示例数据")
        return

    # 构建或获取接触网络
    if st.session_state.get("contact_network") is None:
        df = st.session_state.ap_log_df
        threshold_minutes = st.session_state.get("threshold_minutes", 30.0)
        builder, events, device_types = build_contact_network(df, threshold_minutes)
        st.session_state.contact_network = builder
        st.session_state.contact_events = events
        st.session_state.device_types = device_types
    else:
        builder = st.session_state.contact_network
        events = st.session_state.contact_events
        device_types = st.session_state.device_types

    # 渲染设备输入框
    device_input = render_device_input()

    if device_input:
        # 检查设备是否在网络中
        graph = builder.graph
        if graph is None or not graph.has_node(device_input):
            st.error(f"❌ 未找到设备 {device_input[:20]}... 在接触网络中")
            return

        # 获取邻居
        neighbors = builder.get_neighbors(device_input)

        # 渲染统计信息
        render_device_stats(device_input, neighbors, device_types)
        st.divider()

        # 渲染网络子图
        st.subheader("🕸️ 接触网络子图")
        fig = create_subgraph_visualization(builder, device_types, device_input)
        if fig.data:
            st.plotly_chart(fig, use_container_width=True)

            # 图例说明
            st.markdown("""
            **图例说明：**
            - 🔴 红色节点：患者
            - 🔵 蓝色节点：医护人员
            - ⚫ 灰色节点：其他类型设备
            - 🟠 橙色边：与目标设备的接触
            - 线条粗细：表示累计接触时长
            """)
        else:
            st.info("该设备暂无接触网络数据")
        st.divider()

        # 渲染邻居汇总
        render_neighbor_summary(device_input, neighbors, device_types)
        st.divider()

        # 渲染接触详情
        render_contact_details(device_input, neighbors, device_types, events)

        # 渲染报告导出
        render_report_export(device_input, events, neighbors)


if __name__ == "__main__":
    main()