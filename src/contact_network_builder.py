"""
接触网络构建器
从接触事件列表构建 NetworkX 无向加权接触网络图
"""

from dataclasses import dataclass
from typing import Optional

import networkx as nx

from .contact_engine import ContactEvent


@dataclass
class NetworkStats:
    """网络基本统计"""
    num_nodes: int
    num_edges: int
    avg_degree: float
    avg_weight: float
    max_degree: int
    max_weight: float
    density: float


class ContactNetworkBuilder:
    """
    接触网络构建器

    从接触事件列表构建无向加权图，节点为设备，边权重为累计接触时长
    """

    def __init__(self):
        self._graph: Optional[nx.Graph] = None
        self._events: list[ContactEvent] = []

    def build_network(self, events: list[ContactEvent]) -> nx.Graph:
        """
        从接触事件列表构建 NetworkX 无向加权图

        Args:
            events: 接触事件列表

        Returns:
            NetworkX 无向加权图
            - 节点：设备标识符（device_mac 或 device_id）
            - 边权重：两设备间累计接触时长（分钟）
        """
        self._events = events
        self._graph = nx.Graph()

        # 遍历所有接触事件，构建/更新边
        for event in events:
            node_a = event.device_a
            node_b = event.device_b
            duration = event.duration_minutes

            # 如果边已存在，累加权重；否则创建新边
            if self._graph.has_edge(node_a, node_b):
                self._graph[node_a][node_b]["weight"] += duration
                # 追加共享的AP和时间信息
                self._graph[node_a][node_b]["contacts"].append({
                    "ap_mac": event.ap_mac,
                    "location": event.location,
                    "start_time": event.start_time,
                    "end_time": event.end_time,
                    "duration": duration,
                })
            else:
                self._graph.add_edge(node_a, node_b, weight=duration, contacts=[{
                    "ap_mac": event.ap_mac,
                    "location": event.location,
                    "start_time": event.start_time,
                    "end_time": event.end_time,
                    "duration": duration,
                }])

        return self._graph

    def get_network_stats(self) -> NetworkStats:
        """
        返回网络基本统计

        Returns:
            NetworkStats 对象，包含节点数、边数、平均度数、平均权重等
        """
        if self._graph is None:
            raise ValueError("Network not built yet. Call build_network() first.")

        num_nodes = self._graph.number_of_nodes()
        num_edges = self._graph.number_of_edges()

        if num_nodes == 0:
            return NetworkStats(
                num_nodes=0,
                num_edges=0,
                avg_degree=0.0,
                avg_weight=0.0,
                max_degree=0,
                max_weight=0.0,
                density=0.0,
            )

        # 计算度数统计
        degrees = dict(self._graph.degree())
        max_degree = max(degrees.values()) if degrees else 0

        # 计算权重统计
        weights = [d["weight"] for _, _, d in self._graph.edges(data=True)]
        avg_weight = sum(weights) / len(weights) if weights else 0.0
        max_weight = max(weights) if weights else 0.0

        # 平均度数
        avg_degree = sum(degrees.values()) / num_nodes

        # 网络密度
        density = nx.density(self._graph)

        return NetworkStats(
            num_nodes=num_nodes,
            num_edges=num_edges,
            avg_degree=avg_degree,
            avg_weight=avg_weight,
            max_degree=max_degree,
            max_weight=max_weight,
            density=density,
        )

    def get_neighbors(
        self, device: str, min_duration: float = 0
    ) -> list[dict]:
        """
        查询某设备的所有接触设备及累计时长

        Args:
            device: 设备标识符
            min_duration: 最小接触时长过滤（分钟），默认0

        Returns:
            接触设备列表，每项包含：
            - neighbor: 对方设备ID
            - total_duration: 累计接触时长
            - contact_count: 接触次数
            - locations: 接触地点列表
        """
        if self._graph is None:
            raise ValueError("Network not built yet. Call build_network() first.")

        if not self._graph.has_node(device):
            return []

        neighbors_data = []

        for neighbor in self._graph.neighbors(device):
            edge_data = self._graph[device][neighbor]
            total_duration = edge_data["weight"]
            contacts = edge_data["contacts"]

            if total_duration < min_duration:
                continue

            # 收集所有接触地点
            locations = list(set(c["location"] for c in contacts))

            neighbors_data.append({
                "neighbor": neighbor,
                "total_duration": total_duration,
                "contact_count": len(contacts),
                "locations": locations,
            })

        # 按累计时长降序排序
        neighbors_data.sort(key=lambda x: x["total_duration"], reverse=True)

        return neighbors_data

    def get_adjacency_matrix(self) -> tuple[list[str], list[str], list[list[float]]]:
        """
        获取邻接矩阵

        Returns:
            (nodes, nodes, matrix) - 节点列表和对应的邻接矩阵
        """
        if self._graph is None:
            raise ValueError("Network not built yet. Call build_network() first.")

        nodes = list(self._graph.nodes())
        n = len(nodes)
        matrix = [[0.0] * n for _ in range(n)]
        node_idx = {node: i for i, node in enumerate(nodes)}

        for u, v, data in self._graph.edges(data=True):
            i, j = node_idx[u], node_idx[v]
            matrix[i][j] = data["weight"]
            matrix[j][i] = data["weight"]

        return nodes, nodes, matrix

    def export_edge_list(self) -> list[dict]:
        """
        导出边列表（用于 JSON/CSV 输出）

        Returns:
            边列表，每条边包含 device_a, device_b, total_duration, contact_count
        """
        if self._graph is None:
            raise ValueError("Network not built yet. Call build_network() first.")

        edges = []
        for u, v, data in self._graph.edges(data=True):
            edges.append({
                "device_a": u,
                "device_b": v,
                "total_duration_minutes": data["weight"],
                "contact_count": len(data["contacts"]),
            })

        # 按累计时长降序排序
        edges.sort(key=lambda x: x["total_duration_minutes"], reverse=True)

        return edges

    @property
    def graph(self) -> Optional[nx.Graph]:
        """返回构建好的 NetworkX 图"""
        return self._graph

    @property
    def events(self) -> list[ContactEvent]:
        """返回输入的接触事件列表"""
        return self._events
