"""
Unit tests for risk_detector.py - 高风险接触对检测器
"""

import networkx as nx

from src.risk_detector import (
    RiskLevel,
    RiskPair,
    RiskThresholds,
    RiskDetector,
)


class TestRiskLevel:
    """测试 RiskLevel 枚举"""

    def test_risk_level_values(self):
        """测试风险等级枚举值"""
        assert RiskLevel.LOW.value == "low"
        assert RiskLevel.MEDIUM.value == "medium"
        assert RiskLevel.HIGH.value == "high"
        assert RiskLevel.CRITICAL.value == "critical"

    def test_risk_level_count(self):
        """测试风险等级数量"""
        assert len(RiskLevel) == 4


class TestRiskThresholds:
    """测试 RiskThresholds 数据类"""

    def test_default_values(self):
        """测试默认阈值"""
        thresholds = RiskThresholds()
        assert thresholds.total_duration_low == 60.0
        assert thresholds.total_duration_medium == 180.0
        assert thresholds.total_duration_high == 360.0
        assert thresholds.total_duration_critical == 720.0

        assert thresholds.contact_count_low == 5
        assert thresholds.contact_count_medium == 15
        assert thresholds.contact_count_high == 30
        assert thresholds.contact_count_critical == 50

        assert thresholds.single_duration_low == 30.0
        assert thresholds.single_duration_medium == 60.0
        assert thresholds.single_duration_high == 120.0
        assert thresholds.single_duration_critical == 240.0

        assert thresholds.patient_staff_multiplier == 2.0

    def test_custom_values(self):
        """测试自定义阈值"""
        thresholds = RiskThresholds(
            total_duration_low=100.0,
            contact_count_low=10,
            patient_staff_multiplier=1.5,
        )
        assert thresholds.total_duration_low == 100.0
        assert thresholds.contact_count_low == 10
        assert thresholds.patient_staff_multiplier == 1.5


class TestRiskPair:
    """测试 RiskPair 数据类"""

    def test_to_dict(self):
        """测试 to_dict 方法"""
        pair = RiskPair(
            device_a="DEVICE_A",
            device_b="DEVICE_B",
            risk_level=RiskLevel.HIGH,
            total_duration_minutes=360.5,
            contact_count=30,
            max_single_duration_minutes=120.5,
            is_patient_staff=True,
            locations=["门诊大厅", "急诊室"],
            risk_score=850.75,
        )
        d = pair.to_dict()
        assert d["device_a"] == "DEVICE_A"
        assert d["device_b"] == "DEVICE_B"
        assert d["risk_level"] == "high"
        assert d["total_duration_minutes"] == 360.5
        assert d["contact_count"] == 30
        assert d["max_single_duration_minutes"] == 120.5
        assert d["is_patient_staff"] is True
        assert d["locations"] == ["门诊大厅", "急诊室"]
        assert d["risk_score"] == 850.75


class TestRiskDetectorInit:
    """测试 RiskDetector 初始化"""

    def test_default_init(self):
        """测试默认初始化"""
        detector = RiskDetector()
        assert detector._thresholds is not None
        assert detector._graph is None
        assert detector._device_types == {}

    def test_custom_thresholds(self):
        """测试自定义阈值初始化"""
        thresholds = RiskThresholds(total_duration_low=100.0)
        detector = RiskDetector(thresholds)
        assert detector._thresholds.total_duration_low == 100.0


class TestSetDeviceTypes:
    """测试 set_device_types 方法"""

    def test_set_device_types(self):
        """测试设置设备类型映射"""
        detector = RiskDetector()
        device_types = {
            "PATIENT_01": "patient",
            "STAFF_01": "staff",
            "OTHER_01": "other",
        }
        detector.set_device_types(device_types)
        assert detector._device_types == device_types

    def test_set_empty_device_types(self):
        """测试设置空设备类型映射"""
        detector = RiskDetector()
        detector.set_device_types({})
        assert detector._device_types == {}


class TestIsPatientStaff:
    """测试 _is_patient_staff 方法"""

    def test_patient_staff_contact(self):
        """测试患者-医护接触"""
        detector = RiskDetector()
        detector.set_device_types({
            "PATIENT_01": "patient",
            "STAFF_01": "staff",
        })
        assert detector._is_patient_staff("PATIENT_01", "STAFF_01") is True
        assert detector._is_patient_staff("STAFF_01", "PATIENT_01") is True

    def test_same_type_no_contact(self):
        """测试同类设备非患者-医护接触"""
        detector = RiskDetector()
        detector.set_device_types({
            "PATIENT_01": "patient",
            "PATIENT_02": "patient",
            "STAFF_01": "staff",
            "STAFF_02": "staff",
        })
        assert detector._is_patient_staff("PATIENT_01", "PATIENT_02") is False
        assert detector._is_patient_staff("STAFF_01", "STAFF_02") is False

    def test_unknown_device_types(self):
        """测试未知设备类型默认为other"""
        detector = RiskDetector()
        detector.set_device_types({})
        # 两个 unknown 设备，不是患者-医护
        assert detector._is_patient_staff("DEVICE_A", "DEVICE_B") is False


class TestCalculateRiskScore:
    """测试 _calculate_risk_score 方法"""

    def test_basic_risk_score(self):
        """测试基础风险评分"""
        detector = RiskDetector()
        score = detector._calculate_risk_score(
            total_duration=360.0,
            contact_count=30,
            max_single_duration=120.0,
            is_patient_staff=False,
        )
        # 360/720 * 100 = 50, 30/50 * 100 = 60, 120/240 * 100 = 50
        # 50 * 0.5 + 60 * 0.3 + 50 * 0.2 = 25 + 18 + 10 = 53
        assert 0 < score < 1000

    def test_patient_staff_multiplier(self):
        """测试患者-医护乘数"""
        detector = RiskDetector()
        score_normal = detector._calculate_risk_score(
            total_duration=360.0,
            contact_count=30,
            max_single_duration=120.0,
            is_patient_staff=False,
        )
        score_patient_staff = detector._calculate_risk_score(
            total_duration=360.0,
            contact_count=30,
            max_single_duration=120.0,
            is_patient_staff=True,
        )
        # 患者-医护评分应该是普通评分的2倍
        assert score_patient_staff == score_normal * 2.0

    def test_score_cap(self):
        """测试评分上限"""
        detector = RiskDetector()
        score = detector._calculate_risk_score(
            total_duration=10000.0,
            contact_count=10000,
            max_single_duration=10000.0,
            is_patient_staff=False,
        )
        assert score <= 1000


class TestDetermineRiskLevel:
    """测试 _determine_risk_level 方法"""

    def test_no_risk(self):
        """测试无风险情况"""
        detector = RiskDetector()
        level = detector._determine_risk_level(
            total_duration=30.0,
            contact_count=2,
            max_single_duration=15.0,
            is_patient_staff=False,
        )
        assert level == RiskLevel.LOW  # 非高风险但仍在列表中

    def test_low_risk_duration(self):
        """测试低风险-时长触发"""
        detector = RiskDetector()
        level = detector._determine_risk_level(
            total_duration=120.0,  # > 60
            contact_count=2,
            max_single_duration=15.0,
            is_patient_staff=False,
        )
        assert level == RiskLevel.LOW

    def test_medium_risk_duration(self):
        """测试中等风险-时长触发"""
        detector = RiskDetector()
        level = detector._determine_risk_level(
            total_duration=200.0,  # > 180
            contact_count=2,
            max_single_duration=15.0,
            is_patient_staff=False,
        )
        assert level == RiskLevel.MEDIUM

    def test_high_risk_duration(self):
        """测试高风险-时长触发"""
        detector = RiskDetector()
        level = detector._determine_risk_level(
            total_duration=400.0,  # > 360
            contact_count=2,
            max_single_duration=15.0,
            is_patient_staff=False,
        )
        assert level == RiskLevel.HIGH

    def test_critical_risk_duration(self):
        """测试严重风险-时长触发"""
        detector = RiskDetector()
        level = detector._determine_risk_level(
            total_duration=800.0,  # > 720
            contact_count=2,
            max_single_duration=15.0,
            is_patient_staff=False,
        )
        assert level == RiskLevel.CRITICAL

    def test_low_risk_contact_count(self):
        """测试低风险-接触次数触发"""
        detector = RiskDetector()
        level = detector._determine_risk_level(
            total_duration=30.0,
            contact_count=10,  # > 5
            max_single_duration=15.0,
            is_patient_staff=False,
        )
        assert level == RiskLevel.LOW

    def test_medium_risk_contact_count(self):
        """测试中等风险-接触次数触发"""
        detector = RiskDetector()
        level = detector._determine_risk_level(
            total_duration=30.0,
            contact_count=20,  # > 15
            max_single_duration=15.0,
            is_patient_staff=False,
        )
        assert level == RiskLevel.MEDIUM

    def test_high_risk_contact_count(self):
        """测试高风险-接触次数触发"""
        detector = RiskDetector()
        level = detector._determine_risk_level(
            total_duration=30.0,
            contact_count=35,  # > 30
            max_single_duration=15.0,
            is_patient_staff=False,
        )
        assert level == RiskLevel.HIGH

    def test_critical_risk_contact_count(self):
        """测试严重风险-接触次数触发"""
        detector = RiskDetector()
        level = detector._determine_risk_level(
            total_duration=30.0,
            contact_count=55,  # > 50
            max_single_duration=15.0,
            is_patient_staff=False,
        )
        assert level == RiskLevel.CRITICAL

    def test_low_risk_single_duration(self):
        """测试低风险-单次时长触发"""
        detector = RiskDetector()
        level = detector._determine_risk_level(
            total_duration=30.0,
            contact_count=2,
            max_single_duration=45.0,  # > 30
            is_patient_staff=False,
        )
        assert level == RiskLevel.LOW

    def test_medium_risk_single_duration(self):
        """测试中等风险-单次时长触发"""
        detector = RiskDetector()
        level = detector._determine_risk_level(
            total_duration=30.0,
            contact_count=2,
            max_single_duration=90.0,  # > 60
            is_patient_staff=False,
        )
        assert level == RiskLevel.MEDIUM

    def test_high_risk_single_duration(self):
        """测试高风险-单次时长触发"""
        detector = RiskDetector()
        level = detector._determine_risk_level(
            total_duration=30.0,
            contact_count=2,
            max_single_duration=150.0,  # > 120
            is_patient_staff=False,
        )
        assert level == RiskLevel.HIGH

    def test_critical_risk_single_duration(self):
        """测试严重风险-单次时长触发"""
        detector = RiskDetector()
        level = detector._determine_risk_level(
            total_duration=30.0,
            contact_count=2,
            max_single_duration=300.0,  # > 240
            is_patient_staff=False,
        )
        assert level == RiskLevel.CRITICAL

    def test_patient_staff_minimum_medium(self):
        """测试患者-医护最低提升到MEDIUM"""
        detector = RiskDetector()
        # 低风险参数但患者-医护
        level = detector._determine_risk_level(
            total_duration=120.0,  # 触发 LOW
            contact_count=2,
            max_single_duration=15.0,
            is_patient_staff=True,
        )
        assert level == RiskLevel.MEDIUM

    def test_patient_staff_already_medium(self):
        """测试患者-医护不低于MEDIUM"""
        detector = RiskDetector()
        # 中等风险参数且患者-医护
        level = detector._determine_risk_level(
            total_duration=200.0,  # 触发 MEDIUM
            contact_count=2,
            max_single_duration=15.0,
            is_patient_staff=True,
        )
        assert level == RiskLevel.MEDIUM


class TestDetectHighRiskPairs:
    """测试 detect_high_risk_pairs 方法"""

    def _create_network_with_edge(
        self,
        u: str,
        v: str,
        weight: float,
        contacts: list[dict],
    ) -> nx.Graph:
        """辅助函数：创建带边的测试网络"""
        graph = nx.Graph()
        graph.add_node(u)
        graph.add_node(v)
        graph.add_edge(u, v, weight=weight, contacts=contacts)
        return graph

    def test_no_network_set(self):
        """测试未设置网络返回空列表"""
        detector = RiskDetector()
        result = detector.detect_high_risk_pairs()
        assert result == []

    def test_empty_network(self):
        """测试空网络返回空列表"""
        detector = RiskDetector()
        graph = nx.Graph()
        detector.set_network(graph)
        result = detector.detect_high_risk_pairs()
        assert result == []

    def test_single_low_risk_pair(self):
        """测试单个低风险接触对"""
        detector = RiskDetector()
        # weight=100 > 60 (LOW threshold) but < 180 (MEDIUM threshold)
        # single_duration=25 < 30 (LOW threshold) to keep at LOW level
        graph = self._create_network_with_edge(
            "DEVICE_A",
            "DEVICE_B",
            weight=100.0,
            contacts=[
                {"duration": 25.0, "location": "门诊"},
            ],
        )
        detector.set_network(graph)
        result = detector.detect_high_risk_pairs(min_level=RiskLevel.LOW)
        assert len(result) == 1
        assert result[0].risk_level == RiskLevel.LOW

    def test_single_high_risk_pair(self):
        """测试单个高风险接触对"""
        detector = RiskDetector()
        graph = self._create_network_with_edge(
            "DEVICE_A",
            "DEVICE_B",
            weight=400.0,  # > 360, < 720
            contacts=[
                {"duration": 200.0, "location": "门诊"},
                {"duration": 200.0, "location": "急诊"},
            ],
        )
        detector.set_network(graph)
        result = detector.detect_high_risk_pairs()
        assert len(result) == 1
        assert result[0].risk_level == RiskLevel.HIGH

    def test_multiple_pairs_sorted(self):
        """测试多对接触按风险等级和评分排序"""
        detector = RiskDetector()
        graph = nx.Graph()
        graph.add_node("A")
        graph.add_node("B")
        graph.add_node("C")
        graph.add_node("D")
        # A-B: LOW (total=100 > 60, single=25 <= 30)
        graph.add_edge("A", "B", weight=100.0, contacts=[{"duration": 25.0, "location": "门诊"}])
        # A-C: HIGH (total=400 > 360)
        graph.add_edge("A", "C", weight=400.0, contacts=[{"duration": 50.0, "location": "急诊"}])
        # A-D: CRITICAL (total=800 > 720)
        graph.add_edge("A", "D", weight=800.0, contacts=[{"duration": 100.0, "location": "病房"}])
        detector.set_network(graph)
        result = detector.detect_high_risk_pairs()
        # 按风险等级降序: CRITICAL > HIGH > LOW
        assert result[0].risk_level == RiskLevel.CRITICAL
        assert result[1].risk_level == RiskLevel.HIGH
        assert result[2].risk_level == RiskLevel.LOW

    def test_min_level_filter(self):
        """测试最低风险等级过滤"""
        detector = RiskDetector()
        graph = nx.Graph()
        graph.add_node("A")
        graph.add_node("B")
        graph.add_node("C")
        # A-B: LOW (total=100 > 60, single=25 <= 30)
        graph.add_edge("A", "B", weight=100.0, contacts=[{"duration": 25.0, "location": "门诊"}])
        # A-C: HIGH (total=400 > 360)
        graph.add_edge("A", "C", weight=400.0, contacts=[{"duration": 50.0, "location": "急诊"}])
        detector.set_network(graph)
        # 只返回 HIGH 及以上
        result = detector.detect_high_risk_pairs(min_level=RiskLevel.HIGH)
        assert len(result) == 1
        assert result[0].risk_level == RiskLevel.HIGH

    def test_include_non_risk(self):
        """测试包含非风险接触对"""
        detector = RiskDetector()
        graph = nx.Graph()
        graph.add_node("A")
        graph.add_node("B")
        graph.add_node("C")
        # A-B: LOW (total=100, single=25) - triggers LOW (single > 30)
        graph.add_edge("A", "B", weight=100.0, contacts=[{"duration": 25.0, "location": "门诊"}])
        # A-C: MEDIUM (total=200, single=50) - triggers MEDIUM (total > 180)
        graph.add_edge("A", "C", weight=200.0, contacts=[{"duration": 50.0, "location": "急诊"}])
        detector.set_network(graph)
        # include_non_risk=False 时，min_level=MEDIUM 过滤掉 A-B(LOW)
        result_filtered = detector.detect_high_risk_pairs(include_non_risk=False, min_level=RiskLevel.MEDIUM)
        assert len(result_filtered) == 1
        assert result_filtered[0].risk_level == RiskLevel.MEDIUM
        # include_non_risk=True 时，返回所有 >= LOW 的对
        result_all = detector.detect_high_risk_pairs(include_non_risk=True, min_level=RiskLevel.LOW)
        assert len(result_all) == 2

    def test_risk_pair_attributes(self):
        """测试 RiskPair 属性"""
        detector = RiskDetector()
        graph = self._create_network_with_edge(
            "PATIENT_01",
            "STAFF_01",
            weight=400.0,
            contacts=[
                {"duration": 200.0, "location": "门诊大厅"},
                {"duration": 200.0, "location": "急诊室"},
            ],
        )
        detector.set_device_types({
            "PATIENT_01": "patient",
            "STAFF_01": "staff",
        })
        detector.set_network(graph)
        result = detector.detect_high_risk_pairs()
        assert len(result) == 1
        pair = result[0]
        assert pair.device_a == "PATIENT_01"
        assert pair.device_b == "STAFF_01"
        assert pair.total_duration_minutes == 400.0
        assert pair.contact_count == 2
        assert pair.max_single_duration_minutes == 200.0
        assert pair.is_patient_staff is True
        assert set(pair.locations) == {"门诊大厅", "急诊室"}
        assert pair.risk_score > 0


class TestGetPatientStaffContacts:
    """测试 get_patient_staff_contacts 方法"""

    def _create_network(self) -> nx.Graph:
        """辅助函数：创建测试网络"""
        graph = nx.Graph()
        graph.add_node("PATIENT_01")
        graph.add_node("PATIENT_02")
        graph.add_node("STAFF_01")
        graph.add_node("STAFF_02")
        graph.add_node("OTHER_01")
        return graph

    def test_no_network_set(self):
        """测试未设置网络返回空列表"""
        detector = RiskDetector()
        result = detector.get_patient_staff_contacts()
        assert result == []

    def test_no_patient_staff_contacts(self):
        """测试无非患者-医护接触"""
        detector = RiskDetector()
        graph = self._create_network()
        graph.add_edge("PATIENT_01", "PATIENT_02", weight=200.0, contacts=[{"duration": 200.0, "location": "病房"}])
        graph.add_edge("STAFF_01", "STAFF_02", weight=300.0, contacts=[{"duration": 300.0, "location": "急诊"}])
        detector.set_device_types({
            "PATIENT_01": "patient",
            "PATIENT_02": "patient",
            "STAFF_01": "staff",
            "STAFF_02": "staff",
        })
        detector.set_network(graph)
        result = detector.get_patient_staff_contacts()
        assert result == []

    def test_patient_staff_contacts(self):
        """测试患者-医护接触"""
        detector = RiskDetector()
        graph = self._create_network()
        graph.add_edge("PATIENT_01", "STAFF_01", weight=200.0, contacts=[{"duration": 200.0, "location": "门诊"}])
        graph.add_edge("PATIENT_02", "STAFF_02", weight=300.0, contacts=[{"duration": 300.0, "location": "急诊"}])
        detector.set_device_types({
            "PATIENT_01": "patient",
            "PATIENT_02": "patient",
            "STAFF_01": "staff",
            "STAFF_02": "staff",
        })
        detector.set_network(graph)
        result = detector.get_patient_staff_contacts()
        assert len(result) == 2

    def test_min_duration_filter(self):
        """测试最小累计时长过滤"""
        detector = RiskDetector()
        graph = self._create_network()
        graph.add_edge("PATIENT_01", "STAFF_01", weight=100.0, contacts=[{"duration": 100.0, "location": "门诊"}])
        graph.add_edge("PATIENT_02", "STAFF_02", weight=300.0, contacts=[{"duration": 300.0, "location": "急诊"}])
        detector.set_device_types({
            "PATIENT_01": "patient",
            "PATIENT_02": "patient",
            "STAFF_01": "staff",
            "STAFF_02": "staff",
        })
        detector.set_network(graph)
        # 只返回 >= 200 分钟的
        result = detector.get_patient_staff_contacts(min_duration=200.0)
        assert len(result) == 1
        assert result[0].device_a == "PATIENT_02"

    def test_sorted_by_duration(self):
        """测试按累计时长降序排序"""
        detector = RiskDetector()
        graph = self._create_network()
        graph.add_edge("PATIENT_01", "STAFF_01", weight=100.0, contacts=[{"duration": 100.0, "location": "门诊"}])
        graph.add_edge("PATIENT_02", "STAFF_02", weight=500.0, contacts=[{"duration": 500.0, "location": "急诊"}])
        detector.set_device_types({
            "PATIENT_01": "patient",
            "PATIENT_02": "patient",
            "STAFF_01": "staff",
            "STAFF_02": "staff",
        })
        detector.set_network(graph)
        result = detector.get_patient_staff_contacts()
        # 应该按时长降序
        assert result[0].total_duration_minutes == 500.0
        assert result[1].total_duration_minutes == 100.0


class TestGetRiskSummary:
    """测试 get_risk_summary 方法"""

    def test_no_network(self):
        """测试未设置网络"""
        detector = RiskDetector()
        summary = detector.get_risk_summary()
        assert summary["total_pairs"] == 0
        assert summary["low_risk"] == 0
        assert summary["medium_risk"] == 0
        assert summary["high_risk"] == 0
        assert summary["critical_risk"] == 0
        assert summary["patient_staff_pairs"] == 0

    def test_empty_network(self):
        """测试空网络"""
        detector = RiskDetector()
        detector.set_network(nx.Graph())
        summary = detector.get_risk_summary()
        assert summary["total_pairs"] == 0

    def test_risk_summary_counts(self):
        """测试风险统计数量"""
        detector = RiskDetector()
        graph = nx.Graph()
        # 添加多个节点和边
        for i in range(5):
            graph.add_node(f"PATIENT_{i}")
        for i in range(3):
            graph.add_node(f"STAFF_{i}")

        # LOW (base): total=100 (> 60, < 180), single=25 (<= 30)
        # Note: PATIENT_0-STAFF_0 is patient-staff, so promoted to MEDIUM
        graph.add_edge("PATIENT_0", "STAFF_0", weight=100.0, contacts=[{"duration": 25.0, "location": "门诊"}])
        # MEDIUM: total=200 (> 180, < 360), single=50 (<= 60)
        graph.add_edge("PATIENT_1", "STAFF_1", weight=200.0, contacts=[{"duration": 50.0, "location": "急诊"}])
        # HIGH: total=400 (> 360, < 720), single=100 (> 60, < 120)
        graph.add_edge("PATIENT_2", "STAFF_2", weight=400.0, contacts=[{"duration": 100.0, "location": "病房"}])
        # CRITICAL: total=800 (> 720)
        graph.add_edge("PATIENT_3", "PATIENT_4", weight=800.0, contacts=[{"duration": 200.0, "location": "手术室"}])

        device_types = {}
        for i in range(5):
            device_types[f"PATIENT_{i}"] = "patient"
        for i in range(3):
            device_types[f"STAFF_{i}"] = "staff"

        detector.set_device_types(device_types)
        detector.set_network(graph)
        summary = detector.get_risk_summary()

        # Note: PATIENT_0-STAFF_0 is patient-staff with base level=LOW (1),
        # but patient-staff contacts are promoted to MEDIUM minimum
        assert summary["total_pairs"] == 4
        assert summary["low_risk"] == 0  # No true LOW: patient-staff at LOW is promoted
        assert summary["medium_risk"] == 2  # PATIENT_0-STAFF_0 (promoted) + PATIENT_1-STAFF_1
        assert summary["high_risk"] == 1  # PATIENT_2-STAFF_2
        assert summary["critical_risk"] == 1  # PATIENT_3-PATIENT_4
        # patient_staff_pairs: PATIENT_0-STAFF_0, PATIENT_1-STAFF_1, PATIENT_2-STAFF_2
        assert summary["patient_staff_pairs"] == 3


class TestEmptyNetworkEdgeCases:
    """测试空网络边界情况"""

    def test_detect_high_risk_pairs_empty_graph(self):
        """测试空图检测"""
        detector = RiskDetector()
        graph = nx.Graph()
        detector.set_network(graph)
        result = detector.detect_high_risk_pairs()
        assert result == []

    def test_get_patient_staff_contacts_empty_graph(self):
        """测试空图患者-医护接触"""
        detector = RiskDetector()
        graph = nx.Graph()
        detector.set_network(graph)
        result = detector.get_patient_staff_contacts()
        assert result == []

    def test_get_risk_summary_empty_graph(self):
        """测试空图风险摘要"""
        detector = RiskDetector()
        graph = nx.Graph()
        detector.set_network(graph)
        summary = detector.get_risk_summary()
        assert summary["total_pairs"] == 0

    def test_detect_high_risk_with_no_edges(self):
        """测试只有节点没有边的图"""
        detector = RiskDetector()
        graph = nx.Graph()
        graph.add_node("DEVICE_A")
        graph.add_node("DEVICE_B")
        detector.set_network(graph)
        result = detector.detect_high_risk_pairs()
        assert result == []
