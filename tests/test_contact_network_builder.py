"""
Unit tests for contact_network_builder.py - 接触网络构建器
"""

from datetime import datetime, timedelta

import pytest

from src.contact_engine import ContactEvent
from src.contact_network_builder import (
    ContactNetworkBuilder,
)


class TestBuildNetwork:
    """测试 build_network 方法"""

    def _make_events(self, records: list[dict]) -> list[ContactEvent]:
        """辅助函数：从字典列表创建 ContactEvent 列表"""
        events = []
        for r in records:
            events.append(ContactEvent(
                device_a=r["device_a"],
                device_b=r["device_b"],
                ap_mac=r["ap_mac"],
                location=r["location"],
                start_time=r["start_time"],
                end_time=r["end_time"],
                duration_minutes=r["duration_minutes"],
            ))
        return events

    def test_empty_events_returns_empty_graph(self):
        """空事件列表返回空图"""
        builder = ContactNetworkBuilder()
        graph = builder.build_network([])
        assert graph.number_of_nodes() == 0
        assert graph.number_of_edges() == 0

    def test_single_event_creates_two_nodes_one_edge(self):
        """单个接触事件创建两个节点和一条边"""
        builder = ContactNetworkBuilder()
        base = datetime(2024, 1, 1, 8, 0)
        events = self._make_events([{
            "device_a": "DEVICE_A",
            "device_b": "DEVICE_B",
            "ap_mac": "AP001",
            "location": "门诊",
            "start_time": base,
            "end_time": base + timedelta(hours=1),
            "duration_minutes": 60.0,
        }])
        graph = builder.build_network(events)
        assert graph.number_of_nodes() == 2
        assert graph.number_of_edges() == 1
        assert "DEVICE_A" in graph.nodes()
        assert "DEVICE_B" in graph.nodes()

    def test_edge_weight_equals_duration(self):
        """边的权重等于接触时长"""
        builder = ContactNetworkBuilder()
        base = datetime(2024, 1, 1, 8, 0)
        events = self._make_events([{
            "device_a": "DEVICE_A",
            "device_b": "DEVICE_B",
            "ap_mac": "AP001",
            "location": "门诊",
            "start_time": base,
            "end_time": base + timedelta(minutes=45),
            "duration_minutes": 45.0,
        }])
        graph = builder.build_network(events)
        assert graph["DEVICE_A"]["DEVICE_B"]["weight"] == 45.0

    def test_multiple_events_same_pair_accumulates_weight(self):
        """同一对设备的多次接触事件累加权重"""
        builder = ContactNetworkBuilder()
        base = datetime(2024, 1, 1, 8, 0)
        events = self._make_events([
            {
                "device_a": "DEVICE_A",
                "device_b": "DEVICE_B",
                "ap_mac": "AP001",
                "location": "门诊",
                "start_time": base,
                "end_time": base + timedelta(minutes=30),
                "duration_minutes": 30.0,
            },
            {
                "device_a": "DEVICE_A",
                "device_b": "DEVICE_B",
                "ap_mac": "AP001",
                "location": "门诊",
                "start_time": base + timedelta(hours=1),
                "end_time": base + timedelta(hours=1) + timedelta(minutes=30),
                "duration_minutes": 30.0,
            },
        ])
        graph = builder.build_network(events)
        # 两次接触各30分钟，累计60分钟
        assert graph["DEVICE_A"]["DEVICE_B"]["weight"] == 60.0
        # 两次接触，contacts 列表有2项
        assert len(graph["DEVICE_A"]["DEVICE_B"]["contacts"]) == 2

    def test_multiple_events_same_pair_different_aps(self):
        """同一对设备在不同AP下的多次接触"""
        builder = ContactNetworkBuilder()
        base = datetime(2024, 1, 1, 8, 0)
        events = self._make_events([
            {
                "device_a": "DEVICE_A",
                "device_b": "DEVICE_B",
                "ap_mac": "AP001",
                "location": "门诊",
                "start_time": base,
                "end_time": base + timedelta(minutes=30),
                "duration_minutes": 30.0,
            },
            {
                "device_a": "DEVICE_A",
                "device_b": "DEVICE_B",
                "ap_mac": "AP002",
                "location": "急诊",
                "start_time": base + timedelta(hours=1),
                "end_time": base + timedelta(hours=1) + timedelta(minutes=30),
                "duration_minutes": 30.0,
            },
        ])
        graph = builder.build_network(events)
        # 仍然是1条边（因为是无向图）
        assert graph.number_of_edges() == 1
        # 权重累加
        assert graph["DEVICE_A"]["DEVICE_B"]["weight"] == 60.0
        # 2个不同的接触记录
        assert len(graph["DEVICE_A"]["DEVICE_B"]["contacts"]) == 2

    def test_three_devices_two_edges(self):
        """三个设备，两对接触，产生两条边"""
        builder = ContactNetworkBuilder()
        base = datetime(2024, 1, 1, 8, 0)
        events = self._make_events([
            {
                "device_a": "DEVICE_A",
                "device_b": "DEVICE_B",
                "ap_mac": "AP001",
                "location": "门诊",
                "start_time": base,
                "end_time": base + timedelta(minutes=60),
                "duration_minutes": 60.0,
            },
            {
                "device_a": "DEVICE_B",
                "device_b": "DEVICE_C",
                "ap_mac": "AP001",
                "location": "门诊",
                "start_time": base + timedelta(minutes=20),
                "end_time": base + timedelta(hours=2),
                "duration_minutes": 100.0,
            },
        ])
        graph = builder.build_network(events)
        assert graph.number_of_nodes() == 3
        assert graph.number_of_edges() == 2
        assert graph.has_edge("DEVICE_A", "DEVICE_B")
        assert graph.has_edge("DEVICE_B", "DEVICE_C")

    def test_graph_is_undirected(self):
        """图是无向的，节点顺序不影响访问"""
        builder = ContactNetworkBuilder()
        base = datetime(2024, 1, 1, 8, 0)
        events = self._make_events([{
            "device_a": "ZZZZZ",
            "device_b": "AAAAA",
            "ap_mac": "AP001",
            "location": "门诊",
            "start_time": base,
            "end_time": base + timedelta(minutes=60),
            "duration_minutes": 60.0,
        }])
        graph = builder.build_network(events)
        # 无论哪边在前都能访问
        assert graph.has_edge("ZZZZZ", "AAAAA")
        assert graph.has_edge("AAAAA", "ZZZZZ")
        assert graph["AAAAA"]["ZZZZZ"]["weight"] == 60.0

    def test_isolated_device_not_in_graph(self):
        """孤立设备（没有接触）不会被添加到图中"""
        builder = ContactNetworkBuilder()
        base = datetime(2024, 1, 1, 8, 0)
        events = self._make_events([
            {
                "device_a": "DEVICE_A",
                "device_b": "DEVICE_B",
                "ap_mac": "AP001",
                "location": "门诊",
                "start_time": base,
                "end_time": base + timedelta(minutes=60),
                "duration_minutes": 60.0,
            },
            # DEVICE_C 从不与其他设备接触，所以不会出现在图中
        ])
        graph = builder.build_network(events)
        # 只有 A-B 有边，C 是孤立设备，不在图中
        assert graph.has_node("DEVICE_A")
        assert graph.has_node("DEVICE_B")
        assert not graph.has_node("DEVICE_C")
        assert graph.number_of_nodes() == 2

    def test_contacts_stored_in_edge_data(self):
        """接触详情存储在边数据中"""
        builder = ContactNetworkBuilder()
        base = datetime(2024, 1, 1, 8, 0)
        events = self._make_events([{
            "device_a": "DEVICE_A",
            "device_b": "DEVICE_B",
            "ap_mac": "AP001",
            "location": "门诊",
            "start_time": base,
            "end_time": base + timedelta(minutes=60),
            "duration_minutes": 60.0,
        }])
        graph = builder.build_network(events)
        contacts = graph["DEVICE_A"]["DEVICE_B"]["contacts"]
        assert len(contacts) == 1
        assert contacts[0]["ap_mac"] == "AP001"
        assert contacts[0]["location"] == "门诊"
        assert contacts[0]["duration"] == 60.0


class TestGetNetworkStats:
    """测试 get_network_stats 方法"""

    def _make_events(self, records: list[dict]) -> list[ContactEvent]:
        events = []
        for r in records:
            events.append(ContactEvent(
                device_a=r["device_a"],
                device_b=r["device_b"],
                ap_mac=r["ap_mac"],
                location=r["location"],
                start_time=r["start_time"],
                end_time=r["end_time"],
                duration_minutes=r["duration_minutes"],
            ))
        return events

    def test_empty_network_raises_error(self):
        """空网络调用 get_network_stats 前须先 build_network"""
        builder = ContactNetworkBuilder()
        with pytest.raises(ValueError, match="Network not built yet"):
            builder.get_network_stats()

    def test_empty_network_stats(self):
        """空事件列表构建的网络统计正确"""
        builder = ContactNetworkBuilder()
        builder.build_network([])
        stats = builder.get_network_stats()
        assert stats.num_nodes == 0
        assert stats.num_edges == 0
        assert stats.avg_degree == 0.0
        assert stats.avg_weight == 0.0
        assert stats.max_degree == 0
        assert stats.max_weight == 0.0
        assert stats.density == 0.0

    def test_single_edge_network_stats(self):
        """单边网络的统计正确"""
        builder = ContactNetworkBuilder()
        base = datetime(2024, 1, 1, 8, 0)
        events = self._make_events([{
            "device_a": "DEVICE_A",
            "device_b": "DEVICE_B",
            "ap_mac": "AP001",
            "location": "门诊",
            "start_time": base,
            "end_time": base + timedelta(minutes=60),
            "duration_minutes": 60.0,
        }])
        builder.build_network(events)
        stats = builder.get_network_stats()
        assert stats.num_nodes == 2
        assert stats.num_edges == 1
        assert stats.avg_degree == 1.0  # (1+1)/2 = 1.0
        assert stats.avg_weight == 60.0
        assert stats.max_degree == 1
        assert stats.max_weight == 60.0
        assert stats.density == 1.0  # 只有2节点1边，完全连接

    def test_three_devices_network_stats(self):
        """三设备网络的统计正确"""
        builder = ContactNetworkBuilder()
        base = datetime(2024, 1, 1, 8, 0)
        events = self._make_events([
            {
                "device_a": "DEVICE_A",
                "device_b": "DEVICE_B",
                "ap_mac": "AP001",
                "location": "门诊",
                "start_time": base,
                "end_time": base + timedelta(minutes=60),
                "duration_minutes": 60.0,
            },
            {
                "device_a": "DEVICE_B",
                "device_b": "DEVICE_C",
                "ap_mac": "AP001",
                "location": "门诊",
                "start_time": base + timedelta(minutes=20),
                "end_time": base + timedelta(hours=2),
                "duration_minutes": 100.0,
            },
        ])
        builder.build_network(events)
        stats = builder.get_network_stats()
        assert stats.num_nodes == 3
        assert stats.num_edges == 2
        # 度数：A=1, B=2, C=1，平均=(1+2+1)/3=4/3≈1.33
        assert abs(stats.avg_degree - 4.0 / 3.0) < 0.01
        # 权重：60和100，平均80
        assert stats.avg_weight == 80.0
        assert stats.max_degree == 2
        assert stats.max_weight == 100.0

    def test_multiple_edges_same_node_stats(self):
        """一个节点连接多条边时的统计"""
        builder = ContactNetworkBuilder()
        base = datetime(2024, 1, 1, 8, 0)
        events = self._make_events([
            {
                "device_a": "DEVICE_A",
                "device_b": "DEVICE_B",
                "ap_mac": "AP001",
                "location": "门诊",
                "start_time": base,
                "end_time": base + timedelta(minutes=60),
                "duration_minutes": 60.0,
            },
            {
                "device_a": "DEVICE_A",
                "device_b": "DEVICE_C",
                "ap_mac": "AP001",
                "location": "门诊",
                "start_time": base,
                "end_time": base + timedelta(minutes=60),
                "duration_minutes": 30.0,
            },
        ])
        builder.build_network(events)
        stats = builder.get_network_stats()
        assert stats.num_nodes == 3
        assert stats.num_edges == 2
        # A 连接两条边，度数=2；B和C各1条
        assert stats.max_degree == 2
        # 权重最大的是60
        assert stats.max_weight == 60.0


class TestGetNeighbors:
    """测试 get_neighbors 方法"""

    def _make_events(self, records: list[dict]) -> list[ContactEvent]:
        events = []
        for r in records:
            events.append(ContactEvent(
                device_a=r["device_a"],
                device_b=r["device_b"],
                ap_mac=r["ap_mac"],
                location=r["location"],
                start_time=r["start_time"],
                end_time=r["end_time"],
                duration_minutes=r["duration_minutes"],
            ))
        return events

    def test_not_built_raises_error(self):
        """未构建网络前调用抛出异常"""
        builder = ContactNetworkBuilder()
        with pytest.raises(ValueError, match="Network not built yet"):
            builder.get_neighbors("DEVICE_A")

    def test_device_not_in_graph_returns_empty(self):
        """设备不在图中返回空列表"""
        builder = ContactNetworkBuilder()
        base = datetime(2024, 1, 1, 8, 0)
        events = self._make_events([{
            "device_a": "DEVICE_A",
            "device_b": "DEVICE_B",
            "ap_mac": "AP001",
            "location": "门诊",
            "start_time": base,
            "end_time": base + timedelta(minutes=60),
            "duration_minutes": 60.0,
        }])
        builder.build_network(events)
        assert builder.get_neighbors("NOT_EXIST") == []

    def test_single_neighbor(self):
        """单个邻居的返回数据正确"""
        builder = ContactNetworkBuilder()
        base = datetime(2024, 1, 1, 8, 0)
        events = self._make_events([{
            "device_a": "DEVICE_A",
            "device_b": "DEVICE_B",
            "ap_mac": "AP001",
            "location": "门诊",
            "start_time": base,
            "end_time": base + timedelta(minutes=45),
            "duration_minutes": 45.0,
        }])
        builder.build_network(events)
        neighbors = builder.get_neighbors("DEVICE_A")
        assert len(neighbors) == 1
        assert neighbors[0]["neighbor"] == "DEVICE_B"
        assert neighbors[0]["total_duration"] == 45.0
        assert neighbors[0]["contact_count"] == 1

    def test_neighbors_sorted_by_duration(self):
        """邻居按累计时长降序排列"""
        builder = ContactNetworkBuilder()
        base = datetime(2024, 1, 1, 8, 0)
        events = self._make_events([
            {
                "device_a": "DEVICE_A",
                "device_b": "DEVICE_B",
                "ap_mac": "AP001",
                "location": "门诊",
                "start_time": base,
                "end_time": base + timedelta(minutes=30),
                "duration_minutes": 30.0,
            },
            {
                "device_a": "DEVICE_A",
                "device_b": "DEVICE_C",
                "ap_mac": "AP001",
                "location": "急诊",
                "start_time": base,
                "end_time": base + timedelta(minutes=90),
                "duration_minutes": 90.0,
            },
        ])
        builder.build_network(events)
        neighbors = builder.get_neighbors("DEVICE_A")
        assert len(neighbors) == 2
        assert neighbors[0]["neighbor"] == "DEVICE_C"  # 90分钟排第一
        assert neighbors[1]["neighbor"] == "DEVICE_B"  # 30分钟排第二

    def test_min_duration_filter(self):
        """最小接触时长过滤"""
        builder = ContactNetworkBuilder()
        base = datetime(2024, 1, 1, 8, 0)
        events = self._make_events([
            {
                "device_a": "DEVICE_A",
                "device_b": "DEVICE_B",
                "ap_mac": "AP001",
                "location": "门诊",
                "start_time": base,
                "end_time": base + timedelta(minutes=30),
                "duration_minutes": 30.0,
            },
            {
                "device_a": "DEVICE_A",
                "device_b": "DEVICE_C",
                "ap_mac": "AP001",
                "location": "急诊",
                "start_time": base,
                "end_time": base + timedelta(minutes=90),
                "duration_minutes": 90.0,
            },
        ])
        builder.build_network(events)
        # 过滤掉小于60分钟的
        neighbors = builder.get_neighbors("DEVICE_A", min_duration=60.0)
        assert len(neighbors) == 1
        assert neighbors[0]["neighbor"] == "DEVICE_C"

    def test_multiple_contacts_same_neighbor(self):
        """与同一邻居多次接触，返回累加数据"""
        builder = ContactNetworkBuilder()
        base = datetime(2024, 1, 1, 8, 0)
        events = self._make_events([
            {
                "device_a": "DEVICE_A",
                "device_b": "DEVICE_B",
                "ap_mac": "AP001",
                "location": "门诊",
                "start_time": base,
                "end_time": base + timedelta(minutes=30),
                "duration_minutes": 30.0,
            },
            {
                "device_a": "DEVICE_A",
                "device_b": "DEVICE_B",
                "ap_mac": "AP001",
                "location": "门诊",
                "start_time": base + timedelta(hours=1),
                "end_time": base + timedelta(hours=1) + timedelta(minutes=30),
                "duration_minutes": 30.0,
            },
        ])
        builder.build_network(events)
        neighbors = builder.get_neighbors("DEVICE_A")
        assert len(neighbors) == 1
        assert neighbors[0]["neighbor"] == "DEVICE_B"
        assert neighbors[0]["total_duration"] == 60.0  # 累加
        assert neighbors[0]["contact_count"] == 2  # 2次接触

    def test_locations_collected(self):
        """接触地点收集正确"""
        builder = ContactNetworkBuilder()
        base = datetime(2024, 1, 1, 8, 0)
        events = self._make_events([
            {
                "device_a": "DEVICE_A",
                "device_b": "DEVICE_B",
                "ap_mac": "AP001",
                "location": "门诊",
                "start_time": base,
                "end_time": base + timedelta(minutes=30),
                "duration_minutes": 30.0,
            },
            {
                "device_a": "DEVICE_A",
                "device_b": "DEVICE_B",
                "ap_mac": "AP002",
                "location": "急诊",
                "start_time": base + timedelta(hours=1),
                "end_time": base + timedelta(hours=1) + timedelta(minutes=30),
                "duration_minutes": 30.0,
            },
        ])
        builder.build_network(events)
        neighbors = builder.get_neighbors("DEVICE_A")
        assert len(neighbors) == 1
        locations = neighbors[0]["locations"]
        assert "门诊" in locations
        assert "急诊" in locations


class TestGetAdjacencyMatrix:
    """测试 get_adjacency_matrix 方法"""

    def _make_events(self, records: list[dict]) -> list[ContactEvent]:
        events = []
        for r in records:
            events.append(ContactEvent(
                device_a=r["device_a"],
                device_b=r["device_b"],
                ap_mac=r["ap_mac"],
                location=r["location"],
                start_time=r["start_time"],
                end_time=r["end_time"],
                duration_minutes=r["duration_minutes"],
            ))
        return events

    def test_not_built_raises_error(self):
        """未构建网络前调用抛出异常"""
        builder = ContactNetworkBuilder()
        with pytest.raises(ValueError, match="Network not built yet"):
            builder.get_adjacency_matrix()

    def test_empty_network(self):
        """空网络返回空矩阵"""
        builder = ContactNetworkBuilder()
        builder.build_network([])
        nodes, nodes2, matrix = builder.get_adjacency_matrix()
        assert nodes == []
        assert nodes2 == []
        assert matrix == []

    def test_single_edge_matrix(self):
        """单边网络的邻接矩阵正确"""
        builder = ContactNetworkBuilder()
        base = datetime(2024, 1, 1, 8, 0)
        events = self._make_events([{
            "device_a": "DEVICE_A",
            "device_b": "DEVICE_B",
            "ap_mac": "AP001",
            "location": "门诊",
            "start_time": base,
            "end_time": base + timedelta(minutes=45),
            "duration_minutes": 45.0,
        }])
        builder.build_network(events)
        nodes, nodes2, matrix = builder.get_adjacency_matrix()
        assert len(nodes) == 2
        assert matrix[0][1] == 45.0
        assert matrix[1][0] == 45.0  # 对称


class TestExportEdgeList:
    """测试 export_edge_list 方法"""

    def _make_events(self, records: list[dict]) -> list[ContactEvent]:
        events = []
        for r in records:
            events.append(ContactEvent(
                device_a=r["device_a"],
                device_b=r["device_b"],
                ap_mac=r["ap_mac"],
                location=r["location"],
                start_time=r["start_time"],
                end_time=r["end_time"],
                duration_minutes=r["duration_minutes"],
            ))
        return events

    def test_not_built_raises_error(self):
        """未构建网络前调用抛出异常"""
        builder = ContactNetworkBuilder()
        with pytest.raises(ValueError, match="Network not built yet"):
            builder.export_edge_list()

    def test_empty_network(self):
        """空网络返回空列表"""
        builder = ContactNetworkBuilder()
        builder.build_network([])
        edges = builder.export_edge_list()
        assert edges == []

    def test_single_edge(self):
        """单边网络导出正确"""
        builder = ContactNetworkBuilder()
        base = datetime(2024, 1, 1, 8, 0)
        events = self._make_events([{
            "device_a": "DEVICE_A",
            "device_b": "DEVICE_B",
            "ap_mac": "AP001",
            "location": "门诊",
            "start_time": base,
            "end_time": base + timedelta(minutes=60),
            "duration_minutes": 60.0,
        }])
        builder.build_network(events)
        edges = builder.export_edge_list()
        assert len(edges) == 1
        assert edges[0]["device_a"] == "DEVICE_A"
        assert edges[0]["device_b"] == "DEVICE_B"
        assert edges[0]["total_duration_minutes"] == 60.0
        assert edges[0]["contact_count"] == 1

    def test_sorted_by_duration_desc(self):
        """导出列表按累计时长降序排序"""
        builder = ContactNetworkBuilder()
        base = datetime(2024, 1, 1, 8, 0)
        events = self._make_events([
            {
                "device_a": "DEVICE_A",
                "device_b": "DEVICE_B",
                "ap_mac": "AP001",
                "location": "门诊",
                "start_time": base,
                "end_time": base + timedelta(minutes=30),
                "duration_minutes": 30.0,
            },
            {
                "device_a": "DEVICE_A",
                "device_b": "DEVICE_C",
                "ap_mac": "AP001",
                "location": "急诊",
                "start_time": base,
                "end_time": base + timedelta(minutes=90),
                "duration_minutes": 90.0,
            },
        ])
        builder.build_network(events)
        edges = builder.export_edge_list()
        assert len(edges) == 2
        assert edges[0]["total_duration_minutes"] == 90.0
        assert edges[1]["total_duration_minutes"] == 30.0


class TestProperties:
    """测试属性访问器"""

    def _make_events(self, records: list[dict]) -> list[ContactEvent]:
        events = []
        for r in records:
            events.append(ContactEvent(
                device_a=r["device_a"],
                device_b=r["device_b"],
                ap_mac=r["ap_mac"],
                location=r["location"],
                start_time=r["start_time"],
                end_time=r["end_time"],
                duration_minutes=r["duration_minutes"],
            ))
        return events

    def test_graph_property(self):
        """graph 属性返回构建好的 NetworkX 图"""
        builder = ContactNetworkBuilder()
        base = datetime(2024, 1, 1, 8, 0)
        events = self._make_events([{
            "device_a": "DEVICE_A",
            "device_b": "DEVICE_B",
            "ap_mac": "AP001",
            "location": "门诊",
            "start_time": base,
            "end_time": base + timedelta(minutes=60),
            "duration_minutes": 60.0,
        }])
        builder.build_network(events)
        assert builder.graph is not None
        assert builder.graph.number_of_nodes() == 2

    def test_events_property(self):
        """events 属性返回输入的接触事件列表"""
        builder = ContactNetworkBuilder()
        base = datetime(2024, 1, 1, 8, 0)
        events = self._make_events([{
            "device_a": "DEVICE_A",
            "device_b": "DEVICE_B",
            "ap_mac": "AP001",
            "location": "门诊",
            "start_time": base,
            "end_time": base + timedelta(minutes=60),
            "duration_minutes": 60.0,
        }])
        builder.build_network(events)
        assert builder.events == events
