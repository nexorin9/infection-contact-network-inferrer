"""
Device Query Visualization Components - 设备查询可视化组件

包含设备接触网络子图可视化、报告导出功能。
"""

import json
from datetime import datetime
from typing import TYPE_CHECKING

import plotly.graph_objects as go
import networkx as nx

if TYPE_CHECKING:
    from src.contact_network_builder import ContactNetworkBuilder


def create_subgraph_visualization(
    builder: "ContactNetworkBuilder",
    device_types: dict[str, str],
    target_device: str,
) -> go.Figure:
    """创建指定设备的接触网络子图

    Args:
        builder: ContactNetworkBuilder 实例
        device_types: 设备类型映射
        target_device: 目标设备ID

    Returns:
        Plotly GraphObjects Figure
    """
    graph = builder.graph
    if graph is None or not graph.has_node(target_device):
        return go.Figure()

    # 获取目标设备邻居
    neighbors = builder.get_neighbors(target_device)
    if not neighbors:
        return go.Figure()

    # 获取子图节点（目标设备 + 邻居）
    subgraph_nodes = [target_device] + [n["neighbor"] for n in neighbors]

    # 创建子图
    subgraph = graph.subgraph(subgraph_nodes).copy()

    # 节点颜色映射
    color_map = {
        "patient": "#FF4444",  # 红色 - 患者
        "staff": "#4444FF",    # 蓝色 - 医护人员
        "other": "#999999",    # 灰色 - 其他
        "unknown": "#999999",  # 灰色 - 未知
    }

    # 使用 spring layout
    pos = nx.spring_layout(subgraph, k=2, iterations=50, seed=42)

    # 准备边数据
    edge_x = []
    edge_y = []
    edge_weights = []
    edge_info = []

    for u, v, data in subgraph.edges(data=True):
        weight = data["weight"]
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

        # 目标设备相关的边用特殊颜色
        is_target_edge = target_device in [info["device_a"], info["device_b"]]
        edge_color = "#FF8800" if is_target_edge else "#888888"
        edge_width = normalize_weight(weight) + 1 if is_target_edge else normalize_weight(weight)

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
                width=edge_width,
                color=edge_color,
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
    node_text = []
    node_info = []

    for node in subgraph.nodes():
        x, y = pos[node]
        node_x.append(x)
        node_y.append(y)

        # 节点颜色
        device_type = device_types.get(node, "unknown")
        node_colors.append(color_map.get(device_type, color_map["unknown"]))

        # 目标节点特殊大小
        if node == target_device:
            node_sizes.append(25)
        else:
            degree = subgraph.degree(node)
            node_sizes.append(10 + degree * 2)

        # 显示文本
        type_label = {"patient": "患者", "staff": "医护", "other": "其他"}.get(
            device_type, "未知"
        )
        if node == target_device:
            node_text.append(f"{node[:8]}... (目标)")
        else:
            node_text.append(f"{node[:8]}... ({type_label})")

        # 节点详细信息
        if node == target_device:
            total_duration = sum(n["total_duration"] for n in neighbors)
            node_info.append({
                "device": node,
                "device_type": device_type,
                "type_label": type_label,
                "degree": len(neighbors),
                "total_contacts": len(neighbors),
                "total_duration": total_duration,
                "is_target": True,
            })
        else:
            neighbor_data = next((n for n in neighbors if n["neighbor"] == node), None)
            if neighbor_data:
                node_info.append({
                    "device": node,
                    "device_type": device_type,
                    "type_label": type_label,
                    "degree": subgraph.degree(node),
                    "total_contacts": neighbor_data["contact_count"],
                    "total_duration": neighbor_data["total_duration"],
                    "is_target": False,
                })
            else:
                node_info.append({
                    "device": node,
                    "device_type": device_type,
                    "type_label": type_label,
                    "degree": subgraph.degree(node),
                    "total_contacts": 0,
                    "total_duration": 0,
                    "is_target": False,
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
            line=dict(width=2, color="#333333") if node == target_device else dict(width=1, color="#333333"),
        ),
        customdata=node_info,
        hovertemplate=(
            "<b>%{customdata[0]}</b><br>"
            "类型: %{customdata[2]}<br>"
            "接触设备数: %{customdata[4]}<br>"
            "累计接触时长: %{customdata[5]:.1f} 分钟<br>"
            "<extra></extra>"
        ),
    )

    # 组合所有trace
    fig = go.Figure(data=edge_traces + [node_trace])

    # 更新布局
    fig.update_layout(
        title=dict(
            text=f"📍 设备 {target_device[:12]}... 的接触网络",
            font=dict(size=16),
        ),
        showlegend=False,
        hovermode="closest",
        margin=dict(b=20, l=20, r=20, t=60),
        xaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
        yaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
        height=500,
        plot_bgcolor="#f8f9fa",
    )

    return fig


def generate_device_csv_export(device_events, device: str):
    """生成设备接触明细CSV

    Args:
        device_events: 接触事件列表
        device: 设备ID

    Returns:
        CSV 字节数据
    """
    from src.contact_engine import contacts_to_dataframe

    if not device_events:
        return None

    df = contacts_to_dataframe(device_events)
    return df.to_csv(index=False).encode("utf-8-sig")


def generate_device_json_export(device_events, device: str, neighbors: list, device_types: dict):
    """生成设备接触报告JSON

    Args:
        device_events: 接触事件列表
        device: 设备ID
        neighbors: 邻居设备列表
        device_types: 设备类型映射

    Returns:
        JSON 字节数据
    """
    if not device_events:
        return None

    device_events_data = []
    for event in device_events:
        device_events_data.append({
            "device_a": event.device_a,
            "device_b": event.device_b,
            "ap_mac": event.ap_mac,
            "location": event.location,
            "start_time": event.start_time.isoformat() if event.start_time else None,
            "end_time": event.end_time.isoformat() if event.end_time else None,
            "duration_minutes": event.duration_minutes,
        })

    report_data = {
        "device": device,
        "total_contacts": len(neighbors),
        "total_events": len(device_events),
        "total_duration_minutes": sum(n["total_duration"] for n in neighbors),
        "neighbors": [
            {
                "device": n["neighbor"],
                "device_type": device_types.get(n["neighbor"], "未知"),
                "contact_count": n["contact_count"],
                "total_duration": n["total_duration"],
                "locations": n["locations"],
            }
            for n in neighbors
        ],
        "events": device_events_data,
        "generated_at": datetime.now().isoformat(),
    }

    return json.dumps(report_data, ensure_ascii=False, indent=2).encode("utf-8")


def generate_device_html_export(device_events, device: str, device_types: dict):
    """生成设备接触报告HTML

    Args:
        device_events: 接触事件列表
        device: 设备ID
        device_types: 设备类型映射

    Returns:
        HTML 字节数据
    """
    if not device_events:
        return None

    html_parts = [
        "<!DOCTYPE html>",
        "<html lang='zh-CN'>",
        "<head>",
        "<meta charset='UTF-8'>",
        "<meta name='viewport' content='width=device-width, initial-scale=1.0'>",
        f"<title>设备接触报告 - {device}</title>",
        "<style>",
        "body { font-family: 'Microsoft YaHei', Arial, sans-serif; margin: 40px; background: #f5f5f5; }",
        ".container { max-width: 1000px; margin: 0 auto; background: white; padding: 30px; border-radius: 8px; }",
        "h1 { color: #333; border-bottom: 3px solid #1890ff; padding-bottom: 15px; }",
        "table { width: 100%; border-collapse: collapse; margin: 20px 0; }",
        "th { background: #1890ff; color: white; padding: 12px 8px; text-align: left; }",
        "td { padding: 10px 8px; border-bottom: 1px solid #eee; }",
        "tr:hover { background: #f5f5f5; }",
        ".badge { display: inline-block; padding: 2px 8px; border-radius: 4px; font-size: 12px; }",
        ".badge-patient { background: #fff1f0; color: #cf1322; }",
        ".badge-staff { background: #e6f7ff; color: #1890ff; }",
        ".badge-other { background: #f5f5f5; color: #666; }",
        "</style>",
        "</head>",
        "<body>",
        "<div class='container'>",
        "<h1>设备接触报告</h1>",
        f"<p><strong>设备ID：</strong>{device}</p>",
        f"<p><strong>生成时间：</strong>{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>",
        "<h2>接触明细</h2>",
        "<table>",
        "<thead><tr>",
        "<th>时间</th><th>地点</th><th>对方设备</th><th>类型</th><th>时长(分钟)</th>",
        "</tr></thead><tbody>",
    ]

    for event in device_events:
        other_device = event.device_b if event.device_a == device else event.device_a
        dev_type = device_types.get(other_device, "未知")
        badge_class = {"patient": "badge-patient", "staff": "badge-staff", "other": "badge-other"}.get(
            dev_type, "badge-other"
        )

        html_parts.append("<tr>")
        html_parts.append(f"<td>{event.start_time.strftime('%Y-%m-%d %H:%M') if event.start_time else ''}</td>")
        html_parts.append(f"<td>{event.location}</td>")
        html_parts.append(f"<td>{other_device[:20]}...</td>")
        html_parts.append(f"<td><span class='badge {badge_class}'>{dev_type}</span></td>")
        html_parts.append(f"<td>{event.duration_minutes:.1f}</td>")
        html_parts.append("</tr>")

    html_parts.extend([
        "</tbody></table>",
        "</div>",
        "</body>",
        "</html>",
    ])

    return "\n".join(html_parts).encode("utf-8")