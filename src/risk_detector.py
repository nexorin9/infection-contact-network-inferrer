"""
Risk Detector - 高风险接触对检测器

基于阈值规则检测高风险接触对（累计接触时长>阈值 OR 接触次数>阈值 OR 单次时长>阈值）
支持多维度阈值配置，标记患者-医护之间的接触。
"""

from dataclasses import dataclass
from enum import Enum
from typing import Optional

import networkx as nx


class RiskLevel(Enum):
    """风险等级枚举"""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


@dataclass
class RiskThresholds:
    """风险检测阈值配置"""
    # 累计接触时长阈值（分钟）
    total_duration_low: float = 60.0
    total_duration_medium: float = 180.0
    total_duration_high: float = 360.0
    total_duration_critical: float = 720.0

    # 接触次数阈值
    contact_count_low: int = 5
    contact_count_medium: int = 15
    contact_count_high: int = 30
    contact_count_critical: int = 50

    # 单次接触时长阈值（分钟）
    single_duration_low: float = 30.0
    single_duration_medium: float = 60.0
    single_duration_high: float = 120.0
    single_duration_critical: float = 240.0

    # 患者-医护接触乘数（增加风险权重）
    patient_staff_multiplier: float = 2.0


@dataclass
class RiskPair:
    """高风险接触对"""
    device_a: str
    device_b: str
    risk_level: RiskLevel
    total_duration_minutes: float
    contact_count: int
    max_single_duration_minutes: float
    is_patient_staff: bool
    locations: list[str]
    risk_score: float  # 综合风险评分

    def to_dict(self) -> dict:
        return {
            "device_a": self.device_a,
            "device_b": self.device_b,
            "risk_level": self.risk_level.value,
            "total_duration_minutes": round(self.total_duration_minutes, 2),
            "contact_count": self.contact_count,
            "max_single_duration_minutes": round(self.max_single_duration_minutes, 2),
            "is_patient_staff": self.is_patient_staff,
            "locations": self.locations,
            "risk_score": round(self.risk_score, 2),
        }


class RiskDetector:
    """
    高风险接触对检测器

    基于多维度阈值规则检测高风险接触对，支持：
    - 累计接触时长阈值
    - 接触次数阈值
    - 单次接触最大时长阈值
    - 患者-医护接触标记（增加风险权重）
    """

    def __init__(self, thresholds: Optional[RiskThresholds] = None):
        """
        初始化风险检测器

        Args:
            thresholds: 风险阈值配置，默认使用 RiskThresholds()
        """
        self._thresholds = thresholds or RiskThresholds()
        self._graph: Optional[nx.Graph] = None
        self._device_types: dict[str, str] = {}

    def set_device_types(self, device_types: dict[str, str]) -> None:
        """
        设置设备类型映射

        Args:
            device_types: 设备ID到类型的映射，类型包括 "patient"、"staff"、"other"
        """
        self._device_types = device_types

    def set_network(self, graph: nx.Graph) -> None:
        """
        设置接触网络图（从 ContactNetworkBuilder 构建）

        Args:
            graph: NetworkX 无向加权图
        """
        self._graph = graph

    def _is_patient_staff(self, device_a: str, device_b: str) -> bool:
        """判断是否为患者-医护接触"""
        type_a = self._device_types.get(device_a, "other")
        type_b = self._device_types.get(device_b, "other")

        # 一个是患者，一个是医护人员
        return (type_a == "patient" and type_b == "staff") or \
               (type_a == "staff" and type_b == "patient")

    def _calculate_risk_score(
        self,
        total_duration: float,
        contact_count: int,
        max_single_duration: float,
        is_patient_staff: bool,
    ) -> float:
        """
        计算综合风险评分

        评分维度：
        - 累计时长（分钟）
        - 接触次数
        - 单次最长接触
        - 患者-医护乘数
        """
        threshold = self._thresholds

        # 各维度归一化评分（0-100）
        duration_score = min(100, total_duration / threshold.total_duration_critical * 100)
        count_score = min(100, contact_count / threshold.contact_count_critical * 100)
        single_score = min(100, max_single_duration / threshold.single_duration_critical * 100)

        # 综合评分
        base_score = (duration_score * 0.5 + count_score * 0.3 + single_score * 0.2)

        # 患者-医护增加权重
        if is_patient_staff:
            base_score *= threshold.patient_staff_multiplier

        return min(base_score, 1000)  # 上限1000

    def _determine_risk_level(
        self,
        total_duration: float,
        contact_count: int,
        max_single_duration: float,
        is_patient_staff: bool,
    ) -> RiskLevel:
        """
        基于阈值规则判断风险等级

        判定规则（满足任一条件即触发对应等级）：
        - CRITICAL: 累计>720min OR 次数>50 OR 单次>240min
        - HIGH: 累计>360min OR 次数>30 OR 单次>120min
        - MEDIUM: 累计>180min OR 次数>15 OR 单次>60min
        - LOW: 累计>60min OR 次数>5 OR 单次>30min
        - 否则: 非高风险
        """
        threshold = self._thresholds

        # 计算基础等级
        level = 0  # 0=非高风险, 1=LOW, 2=MEDIUM, 3=HIGH, 4=CRITICAL

        if total_duration > threshold.total_duration_low or \
           contact_count > threshold.contact_count_low or \
           max_single_duration > threshold.single_duration_low:
            level = 1

        if total_duration > threshold.total_duration_medium or \
           contact_count > threshold.contact_count_medium or \
           max_single_duration > threshold.single_duration_medium:
            level = 2

        if total_duration > threshold.total_duration_high or \
           contact_count > threshold.contact_count_high or \
           max_single_duration > threshold.single_duration_high:
            level = 3

        if total_duration > threshold.total_duration_critical or \
           contact_count > threshold.contact_count_critical or \
           max_single_duration > threshold.single_duration_critical:
            level = 4

        # 患者-医护最低提升到 MEDIUM
        if is_patient_staff and level < 2:
            level = 2

        levels = {
            0: RiskLevel.LOW,  # 非高风险但仍在列表中
            1: RiskLevel.LOW,
            2: RiskLevel.MEDIUM,
            3: RiskLevel.HIGH,
            4: RiskLevel.CRITICAL,
        }
        return levels[level]

    def detect_high_risk_pairs(
        self,
        min_level: RiskLevel = RiskLevel.LOW,
        include_non_risk: bool = False,
    ) -> list[RiskPair]:
        """
        返回高风险接触对清单

        Args:
            min_level: 最低风险等级阈值（默认LOW）
            include_non_risk: 是否包含低于min_level的接触对

        Returns:
            RiskPair列表，按风险等级和评分降序排序
        """
        if self._graph is None:
            return []

        risk_pairs: list[RiskPair] = []
        level_order = {
            RiskLevel.LOW: 0,
            RiskLevel.MEDIUM: 1,
            RiskLevel.HIGH: 2,
            RiskLevel.CRITICAL: 3,
        }
        min_level_order = level_order.get(min_level, 0)

        for u, v, data in self._graph.edges(data=True):
            total_duration = data["weight"]
            contacts = data["contacts"]
            contact_count = len(contacts)

            # 计算单次最长接触
            max_single_duration = max(c["duration"] for c in contacts) if contacts else 0.0

            # 收集接触地点
            locations = list(set(c["location"] for c in contacts))

            # 判断患者-医护
            is_patient_staff = self._is_patient_staff(u, v)

            # 判断风险等级
            risk_level = self._determine_risk_level(
                total_duration, contact_count, max_single_duration, is_patient_staff
            )

            # 过滤
            if not include_non_risk and level_order.get(risk_level, 0) < min_level_order:
                continue

            # 计算风险评分
            risk_score = self._calculate_risk_score(
                total_duration, contact_count, max_single_duration, is_patient_staff
            )

            risk_pairs.append(RiskPair(
                device_a=u,
                device_b=v,
                risk_level=risk_level,
                total_duration_minutes=total_duration,
                contact_count=contact_count,
                max_single_duration_minutes=max_single_duration,
                is_patient_staff=is_patient_staff,
                locations=locations,
                risk_score=risk_score,
            ))

        # 按风险等级和评分降序排序
        risk_pairs.sort(key=lambda x: (level_order.get(x.risk_level, 0), x.risk_score), reverse=True)

        return risk_pairs

    def get_patient_staff_contacts(
        self,
        min_duration: float = 0,
    ) -> list[RiskPair]:
        """
        获取患者-医护接触清单

        Args:
            min_duration: 最小累计接触时长（分钟）

        Returns:
            患者-医护接触对列表，按累计时长降序
        """
        if self._graph is None:
            return []

        patient_staff_pairs: list[RiskPair] = []

        for u, v, data in self._graph.edges(data=True):
            if not self._is_patient_staff(u, v):
                continue

            total_duration = data["weight"]
            if total_duration < min_duration:
                continue

            contacts = data["contacts"]
            contact_count = len(contacts)
            max_single_duration = max(c["duration"] for c in contacts) if contacts else 0.0
            locations = list(set(c["location"] for c in contacts))

            risk_score = self._calculate_risk_score(
                total_duration, contact_count, max_single_duration, True
            )

            risk_level = self._determine_risk_level(
                total_duration, contact_count, max_single_duration, True
            )

            patient_staff_pairs.append(RiskPair(
                device_a=u,
                device_b=v,
                risk_level=risk_level,
                total_duration_minutes=total_duration,
                contact_count=contact_count,
                max_single_duration_minutes=max_single_duration,
                is_patient_staff=True,
                locations=locations,
                risk_score=risk_score,
            ))

        # 按累计时长降序排序
        patient_staff_pairs.sort(key=lambda x: x.total_duration_minutes, reverse=True)

        return patient_staff_pairs

    def get_risk_summary(self) -> dict:
        """
        获取风险统计摘要

        Returns:
            包含各风险等级数量的字典
        """
        if self._graph is None:
            return {
                "total_pairs": 0,
                "low_risk": 0,
                "medium_risk": 0,
                "high_risk": 0,
                "critical_risk": 0,
                "patient_staff_pairs": 0,
            }

        all_pairs = self.detect_high_risk_pairs(include_non_risk=True)

        summary = {
            "total_pairs": len(all_pairs),
            "low_risk": sum(1 for p in all_pairs if p.risk_level == RiskLevel.LOW),
            "medium_risk": sum(1 for p in all_pairs if p.risk_level == RiskLevel.MEDIUM),
            "high_risk": sum(1 for p in all_pairs if p.risk_level == RiskLevel.HIGH),
            "critical_risk": sum(1 for p in all_pairs if p.risk_level == RiskLevel.CRITICAL),
            "patient_staff_pairs": sum(1 for p in all_pairs if p.is_patient_staff),
        }

        return summary
