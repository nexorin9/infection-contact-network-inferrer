"""
Network Visualization Module - 接触网络可视化模块

使用 Plotly 实现交互式接触网络图的核心渲染逻辑。
"""

from typing import Optional

import plotly.graph_objects as go
import networkx as nx

from src.contact_engine import ContactEvent
from src.contact_network_builder import ContactNetworkBuilder


def create_network_visualization(
    builder: ContactNetworkBuilder,
    device_types: dict[str, str],
    edge_threshold: float = 0,
) -> go.Figure:
    """创建接触网络可视化

    Args:
        builder: ContactNetworkBuilder 实例
        device_types: 设备类型映射
        edge_threshold: 边权重阈值（只显示权重>=该值的边）

    Returns:
        Plotly GraphObjects Figure
    """
    graph = builder.graph
    if graph is None or graph.number_of_nodes() == 0:
        return go.Figure()

    # 节点颜色映射
    color_map = {
        "patient": "#FF4444",  # 红色 - 患者
        "staff": "#4444FF",    # 蓝色 - 医护人员
        "other": "#999999",    # 灰色 - 其他
        "unknown": "#999999",  # 灰色 - 未知
    }

    # 获取节点位置（使用 spring layout）
    pos = nx.spring_layout(graph, k=2, iterations=50, seed=42)

    # 准备边数据
    edge_x = []
    edge_y = []
    edge_weights = []
    edge_info = []  # 存储边的信息用于hover

    for u, v, data in graph.edges(data=True):
        weight = data["weight"]
        if weight < edge_threshold:
            continue

        x0, y0 = pos[u]
        x1, y1 = pos[v]

        edge_x.extend([x0, x1, None])
        edge_y.extend([y0, y1, None])
        edge_weights.append(weight)
        edge_info.append({
            "device_a": u,
            "device_b": v,
            "weight": weight,
            "contacts": data["contacts"],
        })

    # 创建边
    max_weight = max(edge_weights) if edge_weights else 1
    min_weight = min(edge_weights) if edge_weights else 0

    # 边粗细归一化到 1-10
    def normalize_weight(w):
        if max_weight == min_weight:
            return 5
        return 1 + (w - min_weight) / (max_weight - min_weight) * 9

    edge_traces = []
    for i in range(len(edge_x) // 3):
        start_idx = i * 3
        end_idx = start_idx + 2

        weight = edge_weights[i]
        info = edge_info[i]

        # 构建hover文本
        contact_count = len(info["contacts"])
        locations = list(set(c["location"] for c in info["contacts"]))
        hover_text = (
            f"<b>{info['device_a']}</b> ↔ <b>{info['device_b']}</b><br>"
            f"累计接触时长: {info['weight']:.1f} 分钟<br>"
            f"接触次数: {contact_count}<br>"
            f"接触地点: {', '.join(locations[:3])}"
        )

        edge_trace = go.Scatter(
            x=[edge_x[start_idx], edge_x[end_idx]],
            y=[edge_y[start_idx], edge_y[end_idx]],
            line=dict(
                width=normalize_weight(weight),
                color="#888888",
            ),
            hoverinfo="text",
            hovertext=hover_text,
            mode="lines",
        )
        edge_traces.append(edge_trace)

    # 准备节点数据
    node_x = []
    node_y = []
    node_colors = []
    node_sizes = []
    node_text = []  # 显示文本
    node_info = []  # 详细信息

    for node in graph.nodes():
        x, y = pos[node]
        node_x.append(x)
        node_y.append(y)

        # 节点颜色
        device_type = device_types.get(node, "unknown")
        node_colors.append(color_map.get(device_type, color_map["unknown"]))

        # 节点大小（根据度数）
        degree = graph.degree(node)
        node_sizes.append(10 + degree * 2)

        # 显示文本
        type_label = {"patient": "患者", "staff": "医护", "other": "其他"}.get(
            device_type, "未知"
        )
        node_text.append(f"{node[:8]}... ({type_label})")

        # 节点详细信息
        neighbors = builder.get_neighbors(node)
        total_duration = sum(n["total_duration"] for n in neighbors)
        node_info.append({
            "device": node,
            "device_type": device_type,
            "type_label": type_label,
            "degree": degree,
            "total_contacts": len(neighbors),
            "total_duration": total_duration,
            "neighbors": neighbors,
        })

    # 创建节点
    node_trace = go.Scatter(
        x=node_x,
        y=node_y,
        mode="markers+text",
        hoverinfo="text",
        text=node_text,
        textposition="top center",
        textfont=dict(size=8),
        marker=dict(
            size=node_sizes,
            color=node_colors,
            line=dict(width=1, color="#333333"),
        ),
        customdata=node_info,
        hovertemplate=(
            "<b>%{customdata[0]}</b><br>"
            "类型: %{customdata[2]}<br>"
            "接触设备数: %{customdata[3]}<br>"
            "累计接触时长: %{customdata[5]:.1f} 分钟<br>"
            "<extra></extra>"
        ),
    )

    # 组合所有trace
    fig = go.Figure(data=edge_traces + [node_trace])

    # 更新布局
    fig.update_layout(
        title=dict(
            text="🕸️ 接触网络拓扑图",
            font=dict(size=18),
        ),
        showlegend=False,
        hovermode="closest",
        margin=dict(b=20, l=20, r=20, t=60),
        xaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
        yaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
        height=600,
        plot_bgcolor="#f8f9fa",
    )

    return fig
