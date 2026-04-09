"""
Contact Event Detection Engine - 接触事件检测引擎

基于时空共现规则检测设备间接触事件。
给定两条AP日志记录，判断设备A和设备B是否在同一AP下共现超过阈值时间。
"""

from dataclasses import dataclass
from datetime import datetime

import pandas as pd


@dataclass
class ContactEvent:
    """接触事件数据类

    Attributes:
        device_a: 设备A的MAC地址
        device_b: 设备B的MAC地址
        ap_mac: 共同的AP MAC地址
        location: 位置/科室
        start_time: 接触开始时间
        end_time: 接触结束时间
        duration_minutes: 接触持续时长（分钟）
    """
    device_a: str
    device_b: str
    ap_mac: str
    location: str
    start_time: datetime
    end_time: datetime
    duration_minutes: float

    def to_dict(self) -> dict:
        """转换为字典格式"""
        return {
            "device_a": self.device_a,
            "device_b": self.device_b,
            "ap_mac": self.ap_mac,
            "location": self.location,
            "start_time": self.start_time.isoformat() if self.start_time else None,
            "end_time": self.end_time.isoformat() if self.end_time else None,
            "duration_minutes": round(self.duration_minutes, 2),
        }


def _time_overlap_seconds(
    start1: datetime,
    end1: datetime,
    start2: datetime,
    end2: datetime,
) -> float:
    """计算两个时间段的重叠秒数

    Args:
        start1: 时间段1开始
        end1: 时间段1结束
        start2: 时间段2开始
        end2: 时间段2结束

    Returns:
        重叠的秒数（0表示不重叠）
    """
    overlap_start = max(start1, start2)
    overlap_end = min(end1, end2)

    if overlap_start >= overlap_end:
        return 0.0

    return (overlap_end - overlap_start).total_seconds()


def detect_contacts(
    df: pd.DataFrame,
    threshold_minutes: float = 30.0,
    device_type_col: str = "device_type",
) -> list[ContactEvent]:
    """检测所有设备间的接触事件

    给定AP日志DataFrame，检测所有在同一AP下共现超过阈值时间的设备对。

    Args:
        df: 标准格式的AP日志DataFrame，需包含列：
            - ap_mac: AP MAC地址
            - device_mac: 设备MAC地址
            - location: 位置/科室
            - associate_time: 关联时间（datetime或字符串）
            - disassociate_time: 断联时间（datetime或字符串）
        threshold_minutes: 接触时间阈值（分钟），默认30分钟
            - 只有当两个设备在同一AP下的重叠时间超过此阈值时，才认为是接触
        device_type_col: 设备类型列名（用于日志，可选）

    Returns:
        ContactEvent列表，每个元素表示一对设备之间的一次接触事件

    Example:
        >>> from src.mock_ap_log_generator import generate_ap_log
        >>> from src.contact_engine import detect_contacts
        >>> df = generate_ap_log(n_devices=20, n_aps=3, overlap_rate=0.5, seed=42)
        >>> events = detect_contacts(df, threshold_minutes=30)
        >>> len(events)  # 接触事件数量
    """
    if df is None or df.empty:
        return []

    # 确保datetime列
    df = df.copy()
    for col in ["associate_time", "disassociate_time"]:
        if col in df.columns and not isinstance(df[col].iloc[0], datetime):
            df[col] = pd.to_datetime(df[col], errors="coerce")

    # 过滤无效记录
    df = df.dropna(subset=["associate_time", "disassociate_time", "ap_mac", "device_mac"])
    df = df[df["associate_time"] < df["disassociate_time"]]

    if df.empty:
        return []

    threshold_seconds = threshold_minutes * 60
    contact_events: list[ContactEvent] = []

    # 按AP分组处理
    for ap_mac, ap_group in df.groupby("ap_mac"):
        # 获取该AP下的所有唯一设备
        devices = ap_group["device_mac"].unique()

        # 对每对设备检查是否有时间重叠
        for i in range(len(devices)):
            for j in range(i + 1, len(devices)):
                device_a = devices[i]
                device_b = devices[j]

                # 获取两个设备的日志记录
                records_a = ap_group[ap_group["device_mac"] == device_a]
                records_b = ap_group[ap_group["device_mac"] == device_b]

                # 检查每对记录的时间重叠
                for _, rec_a in records_a.iterrows():
                    for _, rec_b in records_b.iterrows():
                        overlap_sec = _time_overlap_seconds(
                            rec_a["associate_time"],
                            rec_a["disassociate_time"],
                            rec_b["associate_time"],
                            rec_b["disassociate_time"],
                        )

                        if overlap_sec >= threshold_seconds:
                            # 有接触
                            overlap_start = max(
                                rec_a["associate_time"],
                                rec_b["associate_time"],
                            )
                            overlap_end = min(
                                rec_a["disassociate_time"],
                                rec_b["disassociate_time"],
                            )
                            location = str(rec_a.get("location", "未知"))

                            # 确保device_a < device_b（保持一致性）
                            if device_a > device_b:
                                device_a, device_b = device_b, device_a

                            # Convert pandas Timestamp to Python datetime for Streamlit compatibility
                            start_time_py = overlap_start.to_pydatetime() if hasattr(overlap_start, 'to_pydatetime') else overlap_start
                            end_time_py = overlap_end.to_pydatetime() if hasattr(overlap_end, 'to_pydatetime') else overlap_end

                            contact_events.append(
                                ContactEvent(
                                    device_a=device_a,
                                    device_b=device_b,
                                    ap_mac=str(ap_mac),
                                    location=location,
                                    start_time=start_time_py,
                                    end_time=end_time_py,
                                    duration_minutes=overlap_sec / 60.0,
                                )
                            )

    # 按时间排序
    contact_events.sort(key=lambda e: e.start_time)

    return contact_events


def detect_contacts_between(
    df: pd.DataFrame,
    device_a: str,
    device_b: str,
    threshold_minutes: float = 30.0,
) -> list[ContactEvent]:
    """检测两个指定设备之间的接触事件

    Args:
        df: 标准格式的AP日志DataFrame
        device_a: 设备A的MAC地址
        device_b: 设备B的MAC地址
        threshold_minutes: 接触时间阈值（分钟），默认30分钟

    Returns:
        ContactEvent列表，表示设备A和设备B之间的所有接触事件
    """
    if df is None or df.empty:
        return []

    # 确保datetime列
    df = df.copy()
    for col in ["associate_time", "disassociate_time"]:
        if col in df.columns and not isinstance(df[col].iloc[0], datetime):
            df[col] = pd.to_datetime(df[col], errors="coerce")

    # 过滤无效记录
    df = df.dropna(subset=["associate_time", "disassociate_time", "ap_mac", "device_mac"])
    df = df[df["associate_time"] < df["disassociate_time"]]

    if df.empty:
        return []

    # 确保一致性：device_a < device_b
    if device_a > device_b:
        device_a, device_b = device_b, device_a

    threshold_seconds = threshold_minutes * 60
    contact_events: list[ContactEvent] = []

    # 获取两个设备的日志
    records_a = df[df["device_mac"] == device_a]
    records_b = df[df["device_mac"] == device_b]

    if records_a.empty or records_b.empty:
        return []

    # 遍历所有AP
    ap_macs = set(records_a["ap_mac"].unique()) & set(records_b["ap_mac"].unique())

    for ap_mac in ap_macs:
        ap_records_a = records_a[records_a["ap_mac"] == ap_mac]
        ap_records_b = records_b[records_b["ap_mac"] == ap_mac]

        for _, rec_a in ap_records_a.iterrows():
            for _, rec_b in ap_records_b.iterrows():
                overlap_sec = _time_overlap_seconds(
                    rec_a["associate_time"],
                    rec_a["disassociate_time"],
                    rec_b["associate_time"],
                    rec_b["disassociate_time"],
                )

                if overlap_sec >= threshold_seconds:
                    overlap_start = max(rec_a["associate_time"], rec_b["associate_time"])
                    overlap_end = min(rec_a["disassociate_time"], rec_b["disassociate_time"])
                    location = str(rec_a.get("location", "未知"))

                    # Convert pandas Timestamp to Python datetime for Streamlit compatibility
                    start_time_py = overlap_start.to_pydatetime() if hasattr(overlap_start, 'to_pydatetime') else overlap_start
                    end_time_py = overlap_end.to_pydatetime() if hasattr(overlap_end, 'to_pydatetime') else overlap_end

                    contact_events.append(
                        ContactEvent(
                            device_a=device_a,
                            device_b=device_b,
                            ap_mac=str(ap_mac),
                            location=location,
                            start_time=start_time_py,
                            end_time=end_time_py,
                            duration_minutes=overlap_sec / 60.0,
                        )
                    )

    # 按时间排序
    contact_events.sort(key=lambda e: e.start_time)

    return contact_events


def contacts_to_dataframe(contacts: list[ContactEvent]) -> pd.DataFrame:
    """将接触事件列表转换为DataFrame

    Args:
        contacts: ContactEvent列表

    Returns:
        包含所有接触事件的DataFrame
    """
    if not contacts:
        return pd.DataFrame()

    data = [c.to_dict() for c in contacts]
    df = pd.DataFrame(data)

    # 排序
    if not df.empty:
        df = df.sort_values(["start_time", "device_a", "device_b"]).reset_index(drop=True)

    return df
