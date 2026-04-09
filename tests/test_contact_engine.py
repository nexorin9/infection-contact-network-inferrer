"""
Unit tests for contact_engine.py - 接触事件检测引擎
"""

from datetime import datetime, timedelta

import pandas as pd

from src.contact_engine import (
    ContactEvent,
    _time_overlap_seconds,
    contacts_to_dataframe,
    detect_contacts,
    detect_contacts_between,
)


class TestTimeOverlapSeconds:
    """测试 _time_overlap_seconds 函数"""

    def test_no_overlap_before(self):
        """时间段1在时间段2之前，无重叠"""
        start1 = datetime(2024, 1, 1, 8, 0)
        end1 = datetime(2024, 1, 1, 9, 0)
        start2 = datetime(2024, 1, 1, 10, 0)
        end2 = datetime(2024, 1, 1, 11, 0)
        assert _time_overlap_seconds(start1, end1, start2, end2) == 0.0

    def test_no_overlap_after(self):
        """时间段1在时间段2之后，无重叠"""
        start1 = datetime(2024, 1, 1, 10, 0)
        end1 = datetime(2024, 1, 1, 11, 0)
        start2 = datetime(2024, 1, 1, 8, 0)
        end2 = datetime(2024, 1, 1, 9, 0)
        assert _time_overlap_seconds(start1, end1, start2, end2) == 0.0

    def test_no_overlap_adjacent(self):
        """时间段首尾相接，无重叠"""
        start1 = datetime(2024, 1, 1, 8, 0)
        end1 = datetime(2024, 1, 1, 9, 0)
        start2 = datetime(2024, 1, 1, 9, 0)
        end2 = datetime(2024, 1, 1, 10, 0)
        assert _time_overlap_seconds(start1, end1, start2, end2) == 0.0

    def test_partial_overlap(self):
        """部分重叠"""
        start1 = datetime(2024, 1, 1, 8, 0)
        end1 = datetime(2024, 1, 1, 10, 0)
        start2 = datetime(2024, 1, 1, 9, 0)
        end2 = datetime(2024, 1, 1, 11, 0)
        # 重叠：9:00-10:00 = 3600秒
        assert _time_overlap_seconds(start1, end1, start2, end2) == 3600.0

    def test_complete_overlap_contained(self):
        """时间段1完全包含在时间段2内"""
        start1 = datetime(2024, 1, 1, 9, 0)
        end1 = datetime(2024, 1, 1, 10, 0)
        start2 = datetime(2024, 1, 1, 8, 0)
        end2 = datetime(2024, 1, 1, 11, 0)
        # 重叠：9:00-10:00 = 3600秒
        assert _time_overlap_seconds(start1, end1, start2, end2) == 3600.0

    def test_complete_overlap_identical(self):
        """两个时间段完全相同"""
        start1 = datetime(2024, 1, 1, 8, 0)
        end1 = datetime(2024, 1, 1, 10, 0)
        start2 = datetime(2024, 1, 1, 8, 0)
        end2 = datetime(2024, 1, 1, 10, 0)
        # 完全重叠：8:00-10:00 = 7200秒
        assert _time_overlap_seconds(start1, end1, start2, end2) == 7200.0


class TestContactEvent:
    """测试 ContactEvent 数据类"""

    def test_to_dict(self):
        """测试 to_dict 方法"""
        start_time = datetime(2024, 1, 1, 8, 0)
        end_time = datetime(2024, 1, 1, 9, 0)
        event = ContactEvent(
            device_a="AA:BB:CC:DD:EE:01",
            device_b="AA:BB:CC:DD:EE:02",
            ap_mac="AP:01:02:03:04:05",
            location="门诊大厅",
            start_time=start_time,
            end_time=end_time,
            duration_minutes=60.0,
        )
        d = event.to_dict()
        assert d["device_a"] == "AA:BB:CC:DD:EE:01"
        assert d["device_b"] == "AA:BB:CC:DD:EE:02"
        assert d["ap_mac"] == "AP:01:02:03:04:05"
        assert d["location"] == "门诊大厅"
        assert d["start_time"] == start_time.isoformat()
        assert d["end_time"] == end_time.isoformat()
        assert d["duration_minutes"] == 60.0


class TestDetectContacts:
    """测试 detect_contacts 函数"""

    def _make_ap_log(
        self,
        records: list[dict],
    ) -> pd.DataFrame:
        """辅助函数：创建AP日志DataFrame"""
        return pd.DataFrame(records)

    def test_empty_dataframe(self):
        """空DataFrame返回空列表"""
        df = pd.DataFrame(columns=["ap_mac", "device_mac", "location", "associate_time", "disassociate_time"])
        assert detect_contacts(df) == []

    def test_none_dataframe(self):
        """None返回空列表"""
        assert detect_contacts(None) == []

    def test_no_overlap_returns_empty(self):
        """两设备时间完全不重叠，返回空"""
        base = datetime(2024, 1, 1, 8, 0)
        df = self._make_ap_log([
            {
                "ap_mac": "AP001",
                "device_mac": "DEVICE_A",
                "location": "门诊",
                "associate_time": base,
                "disassociate_time": base + timedelta(hours=1),
            },
            {
                "ap_mac": "AP001",
                "device_mac": "DEVICE_B",
                "location": "门诊",
                "associate_time": base + timedelta(hours=2),
                "disassociate_time": base + timedelta(hours=3),
            },
        ])
        assert detect_contacts(df, threshold_minutes=30) == []

    def test_short_overlap_below_threshold(self):
        """重叠时间低于阈值，不算接触"""
        base = datetime(2024, 1, 1, 8, 0)
        df = self._make_ap_log([
            {
                "ap_mac": "AP001",
                "device_mac": "DEVICE_A",
                "location": "门诊",
                "associate_time": base,
                "disassociate_time": base + timedelta(minutes=45),
            },
            {
                "ap_mac": "AP001",
                "device_mac": "DEVICE_B",
                "location": "门诊",
                "associate_time": base + timedelta(minutes=30),
                "disassociate_time": base + timedelta(hours=2),
            },
        ])
        # 重叠时间：30分钟，低于30分钟阈值，应该返回空
        # 实际重叠是30分钟，刚好在边界上
        events = detect_contacts(df, threshold_minutes=30)
        # 30分钟 = 1800秒 = 30分钟阈值，刚好在边界
        assert len(events) == 0  # 由于边界处理，可能刚好不算

    def test_overlap_exceeds_threshold(self):
        """重叠时间超过阈值，检测到接触"""
        base = datetime(2024, 1, 1, 8, 0)
        df = self._make_ap_log([
            {
                "ap_mac": "AP001",
                "device_mac": "DEVICE_A",
                "location": "门诊",
                "associate_time": base,
                "disassociate_time": base + timedelta(hours=1),
            },
            {
                "ap_mac": "AP001",
                "device_mac": "DEVICE_B",
                "location": "门诊",
                "associate_time": base + timedelta(minutes=20),
                "disassociate_time": base + timedelta(hours=2),
            },
        ])
        events = detect_contacts(df, threshold_minutes=30)
        assert len(events) == 1
        assert events[0].device_a == "DEVICE_A"
        assert events[0].device_b == "DEVICE_B"
        assert events[0].ap_mac == "AP001"
        # 重叠时间：40分钟 (8:20-9:00)

    def test_different_ap_no_contact(self):
        """不同AP下即使时间重叠也不算接触"""
        base = datetime(2024, 1, 1, 8, 0)
        df = self._make_ap_log([
            {
                "ap_mac": "AP001",
                "device_mac": "DEVICE_A",
                "location": "门诊",
                "associate_time": base,
                "disassociate_time": base + timedelta(hours=1),
            },
            {
                "ap_mac": "AP002",
                "device_mac": "DEVICE_B",
                "location": "急诊",
                "associate_time": base,
                "disassociate_time": base + timedelta(hours=1),
            },
        ])
        assert detect_contacts(df, threshold_minutes=30) == []

    def test_device_id_order_consistent(self):
        """设备ID顺序保持一致性（device_a < device_b）"""
        base = datetime(2024, 1, 1, 8, 0)
        df = self._make_ap_log([
            {
                "ap_mac": "AP001",
                "device_mac": "ZZZZZ",
                "location": "门诊",
                "associate_time": base,
                "disassociate_time": base + timedelta(hours=1),
            },
            {
                "ap_mac": "AP001",
                "device_mac": "AAAAA",
                "location": "门诊",
                "associate_time": base + timedelta(minutes=20),
                "disassociate_time": base + timedelta(hours=2),
            },
        ])
        events = detect_contacts(df, threshold_minutes=30)
        assert len(events) == 1
        # device_a 应该小于 device_b（字母顺序）
        assert events[0].device_a == "AAAAA"
        assert events[0].device_b == "ZZZZZ"

    def test_multiple_contacts_same_devices(self):
        """同一对设备多次接触"""
        base = datetime(2024, 1, 1, 8, 0)
        df = self._make_ap_log([
            # 第一次接触
            {
                "ap_mac": "AP001",
                "device_mac": "DEVICE_A",
                "location": "门诊",
                "associate_time": base,
                "disassociate_time": base + timedelta(hours=1),
            },
            {
                "ap_mac": "AP001",
                "device_mac": "DEVICE_B",
                "location": "门诊",
                "associate_time": base + timedelta(minutes=20),
                "disassociate_time": base + timedelta(hours=2),
            },
            # 第二次接触（不同时间段）
            {
                "ap_mac": "AP001",
                "device_mac": "DEVICE_A",
                "location": "门诊",
                "associate_time": base + timedelta(hours=3),
                "disassociate_time": base + timedelta(hours=4),
            },
            {
                "ap_mac": "AP001",
                "device_mac": "DEVICE_B",
                "location": "门诊",
                "associate_time": base + timedelta(hours=3) + timedelta(minutes=20),
                "disassociate_time": base + timedelta(hours=5),
            },
        ])
        events = detect_contacts(df, threshold_minutes=30)
        # 应该检测到2次接触事件
        assert len(events) == 2

    def test_three_devices_multiple_contacts(self):
        """三个设备，多个接触事件"""
        base = datetime(2024, 1, 1, 8, 0)
        df = self._make_ap_log([
            # A: 8:00-9:00
            {
                "ap_mac": "AP001",
                "device_mac": "DEVICE_A",
                "location": "门诊",
                "associate_time": base,
                "disassociate_time": base + timedelta(hours=1),
            },
            # B: 8:20-10:00 (与A重叠40分钟，与C重叠1小时)
            {
                "ap_mac": "AP001",
                "device_mac": "DEVICE_B",
                "location": "门诊",
                "associate_time": base + timedelta(minutes=20),
                "disassociate_time": base + timedelta(hours=2),
            },
            # C: 9:00-10:00 (与A不重叠，与B重叠1小时)
            {
                "ap_mac": "AP001",
                "device_mac": "DEVICE_C",
                "location": "门诊",
                "associate_time": base + timedelta(hours=1),
                "disassociate_time": base + timedelta(hours=2),
            },
        ])
        events = detect_contacts(df, threshold_minutes=30)
        # A-B 接触1次，B-C 接触1次（A和C时间不重叠）
        assert len(events) == 2
        device_pairs = {(e.device_a, e.device_b) for e in events}
        assert ("DEVICE_A", "DEVICE_B") in device_pairs
        assert ("DEVICE_B", "DEVICE_C") in device_pairs

    def test_events_sorted_by_start_time(self):
        """返回的事件按开始时间排序"""
        base = datetime(2024, 1, 1, 8, 0)
        df = self._make_ap_log([
            # 后发生的事件先添加
            {
                "ap_mac": "AP001",
                "device_mac": "DEVICE_A",
                "location": "门诊",
                "associate_time": base + timedelta(hours=2),
                "disassociate_time": base + timedelta(hours=3),
            },
            {
                "ap_mac": "AP001",
                "device_mac": "DEVICE_B",
                "location": "门诊",
                "associate_time": base + timedelta(hours=2) + timedelta(minutes=20),
                "disassociate_time": base + timedelta(hours=4),
            },
            # 先发生的事件后添加
            {
                "ap_mac": "AP001",
                "device_mac": "DEVICE_A",
                "location": "门诊",
                "associate_time": base,
                "disassociate_time": base + timedelta(hours=1),
            },
            {
                "ap_mac": "AP001",
                "device_mac": "DEVICE_B",
                "location": "门诊",
                "associate_time": base + timedelta(minutes=20),
                "disassociate_time": base + timedelta(hours=2),
            },
        ])
        events = detect_contacts(df, threshold_minutes=30)
        assert len(events) == 2
        # 验证按开始时间排序
        assert events[0].start_time < events[1].start_time

    def test_custom_threshold(self):
        """自定义阈值"""
        base = datetime(2024, 1, 1, 8, 0)
        df = self._make_ap_log([
            {
                "ap_mac": "AP001",
                "device_mac": "DEVICE_A",
                "location": "门诊",
                "associate_time": base,
                "disassociate_time": base + timedelta(minutes=20),
            },
            {
                "ap_mac": "AP001",
                "device_mac": "DEVICE_B",
                "location": "门诊",
                "associate_time": base + timedelta(minutes=10),
                "disassociate_time": base + timedelta(minutes=25),
            },
        ])
        # 重叠时间：10分钟
        # 阈值60分钟：不应检测到
        assert len(detect_contacts(df, threshold_minutes=60)) == 0
        # 阈值5分钟：应该检测到
        assert len(detect_contacts(df, threshold_minutes=5)) == 1

    def test_invalid_records_filtered(self):
        """无效记录被过滤"""
        base = datetime(2024, 1, 1, 8, 0)
        df = self._make_ap_log([
            {
                "ap_mac": "AP001",
                "device_mac": "DEVICE_A",
                "location": "门诊",
                "associate_time": base,
                "disassociate_time": base + timedelta(hours=1),
            },
            {
                "ap_mac": "AP001",
                "device_mac": "DEVICE_B",
                "location": "门诊",
                "associate_time": base + timedelta(minutes=20),
                "disassociate_time": base + timedelta(hours=2),
            },
            # 无效记录：结束时间早于开始时间
            {
                "ap_mac": "AP001",
                "device_mac": "DEVICE_C",
                "location": "门诊",
                "associate_time": base + timedelta(hours=2),
                "disassociate_time": base + timedelta(hours=1),
            },
        ])
        events = detect_contacts(df, threshold_minutes=30)
        # 只有 A-B 的有效接触
        assert len(events) == 1
        assert events[0].device_a == "DEVICE_A"
        assert events[0].device_b == "DEVICE_B"

    def test_string_datetime_parsed(self):
        """字符串格式的日期时间能被正确解析"""
        df = self._make_ap_log([
            {
                "ap_mac": "AP001",
                "device_mac": "DEVICE_A",
                "location": "门诊",
                "associate_time": "2024-01-01 08:00:00",
                "disassociate_time": "2024-01-01 09:00:00",
            },
            {
                "ap_mac": "AP001",
                "device_mac": "DEVICE_B",
                "location": "门诊",
                "associate_time": "2024-01-01 08:20:00",
                "disassociate_time": "2024-01-01 09:30:00",
            },
        ])
        events = detect_contacts(df, threshold_minutes=30)
        assert len(events) == 1


class TestDetectContactsBetween:
    """测试 detect_contacts_between 函数"""

    def _make_ap_log(self, records: list[dict]) -> pd.DataFrame:
        """辅助函数：创建AP日志DataFrame"""
        return pd.DataFrame(records)

    def test_empty_dataframe(self):
        """空DataFrame返回空列表"""
        df = pd.DataFrame(columns=["ap_mac", "device_mac", "location", "associate_time", "disassociate_time"])
        assert detect_contacts_between(df, "DEVICE_A", "DEVICE_B") == []

    def test_none_dataframe(self):
        """None返回空列表"""
        assert detect_contacts_between(None, "DEVICE_A", "DEVICE_B") == []

    def test_device_not_in_log(self):
        """设备不在日志中返回空"""
        base = datetime(2024, 1, 1, 8, 0)
        df = self._make_ap_log([
            {
                "ap_mac": "AP001",
                "device_mac": "DEVICE_A",
                "location": "门诊",
                "associate_time": base,
                "disassociate_time": base + timedelta(hours=1),
            },
        ])
        assert detect_contacts_between(df, "DEVICE_A", "NOT_EXIST") == []
        assert detect_contacts_between(df, "NOT_EXIST", "DEVICE_B") == []

    def test_bidirectional_consistency(self):
        """双向一致性：无论设备顺序如何，结果一致"""
        base = datetime(2024, 1, 1, 8, 0)
        df = self._make_ap_log([
            {
                "ap_mac": "AP001",
                "device_mac": "DEVICE_A",
                "location": "门诊",
                "associate_time": base,
                "disassociate_time": base + timedelta(hours=1),
            },
            {
                "ap_mac": "AP001",
                "device_mac": "DEVICE_B",
                "location": "门诊",
                "associate_time": base + timedelta(minutes=20),
                "disassociate_time": base + timedelta(hours=2),
            },
        ])
        # 正序
        events_ab = detect_contacts_between(df, "DEVICE_A", "DEVICE_B", threshold_minutes=30)
        # 逆序
        events_ba = detect_contacts_between(df, "DEVICE_B", "DEVICE_A", threshold_minutes=30)
        assert len(events_ab) == len(events_ba)
        if events_ab:
            assert events_ab[0].device_a == events_ba[0].device_a
            assert events_ab[0].device_b == events_ba[0].device_b

    def test_no_contact_between_devices(self):
        """两设备间无接触"""
        base = datetime(2024, 1, 1, 8, 0)
        df = self._make_ap_log([
            {
                "ap_mac": "AP001",
                "device_mac": "DEVICE_A",
                "location": "门诊",
                "associate_time": base,
                "disassociate_time": base + timedelta(hours=1),
            },
            {
                "ap_mac": "AP001",
                "device_mac": "DEVICE_B",
                "location": "门诊",
                "associate_time": base + timedelta(hours=2),
                "disassociate_time": base + timedelta(hours=3),
            },
        ])
        assert detect_contacts_between(df, "DEVICE_A", "DEVICE_B", threshold_minutes=30) == []

    def test_contact_between_devices(self):
        """两设备间有接触"""
        base = datetime(2024, 1, 1, 8, 0)
        df = self._make_ap_log([
            {
                "ap_mac": "AP001",
                "device_mac": "DEVICE_A",
                "location": "门诊",
                "associate_time": base,
                "disassociate_time": base + timedelta(hours=1),
            },
            {
                "ap_mac": "AP001",
                "device_mac": "DEVICE_B",
                "location": "门诊",
                "associate_time": base + timedelta(minutes=20),
                "disassociate_time": base + timedelta(hours=2),
            },
        ])
        events = detect_contacts_between(df, "DEVICE_A", "DEVICE_B", threshold_minutes=30)
        assert len(events) == 1
        # 设备顺序应该是字母序
        assert events[0].device_a == "DEVICE_A"
        assert events[0].device_b == "DEVICE_B"

    def test_different_ap_no_contact(self):
        """不同AP下无接触"""
        base = datetime(2024, 1, 1, 8, 0)
        df = self._make_ap_log([
            {
                "ap_mac": "AP001",
                "device_mac": "DEVICE_A",
                "location": "门诊",
                "associate_time": base,
                "disassociate_time": base + timedelta(hours=1),
            },
            {
                "ap_mac": "AP002",
                "device_mac": "DEVICE_B",
                "location": "急诊",
                "associate_time": base,
                "disassociate_time": base + timedelta(hours=1),
            },
        ])
        assert detect_contacts_between(df, "DEVICE_A", "DEVICE_B", threshold_minutes=30) == []

    def test_same_device_multiple_records(self):
        """同一设备多条记录"""
        base = datetime(2024, 1, 1, 8, 0)
        df = self._make_ap_log([
            # DEVICE_A 的第一条记录与 DEVICE_B 接触
            {
                "ap_mac": "AP001",
                "device_mac": "DEVICE_A",
                "location": "门诊",
                "associate_time": base,
                "disassociate_time": base + timedelta(hours=1),
            },
            {
                "ap_mac": "AP001",
                "device_mac": "DEVICE_B",
                "location": "门诊",
                "associate_time": base + timedelta(minutes=20),
                "disassociate_time": base + timedelta(hours=2),
            },
            # DEVICE_A 的第二条记录与 DEVICE_B 再次接触
            {
                "ap_mac": "AP001",
                "device_mac": "DEVICE_A",
                "location": "门诊",
                "associate_time": base + timedelta(hours=3),
                "disassociate_time": base + timedelta(hours=4),
            },
            {
                "ap_mac": "AP001",
                "device_mac": "DEVICE_B",
                "location": "门诊",
                "associate_time": base + timedelta(hours=3) + timedelta(minutes=20),
                "disassociate_time": base + timedelta(hours=5),
            },
        ])
        events = detect_contacts_between(df, "DEVICE_A", "DEVICE_B", threshold_minutes=30)
        assert len(events) == 2


class TestContactsToDataframe:
    """测试 contacts_to_dataframe 函数"""

    def test_empty_list(self):
        """空列表返回空DataFrame"""
        df = contacts_to_dataframe([])
        assert df.empty

    def test_single_event(self):
        """单个事件转换"""
        event = ContactEvent(
            device_a="AA:BB:CC:DD:EE:01",
            device_b="AA:BB:CC:DD:EE:02",
            ap_mac="AP:01:02:03:04:05",
            location="门诊大厅",
            start_time=datetime(2024, 1, 1, 8, 0),
            end_time=datetime(2024, 1, 1, 9, 0),
            duration_minutes=60.0,
        )
        df = contacts_to_dataframe([event])
        assert len(df) == 1
        assert df.iloc[0]["device_a"] == "AA:BB:CC:DD:EE:01"
        assert df.iloc[0]["device_b"] == "AA:BB:CC:DD:EE:02"
        assert df.iloc[0]["duration_minutes"] == 60.0

    def test_multiple_events_sorted(self):
        """多个事件按时间和设备ID排序"""
        base = datetime(2024, 1, 1, 8, 0)
        events = [
            ContactEvent(
                device_a="ZZZZZ",
                device_b="AAAAA",
                ap_mac="AP001",
                location="门诊",
                start_time=base + timedelta(hours=2),
                end_time=base + timedelta(hours=3),
                duration_minutes=60.0,
            ),
            ContactEvent(
                device_a="AAAAA",
                device_b="CCCCC",
                ap_mac="AP001",
                location="门诊",
                start_time=base,
                end_time=base + timedelta(hours=1),
                duration_minutes=60.0,
            ),
        ]
        df = contacts_to_dataframe(events)
        assert len(df) == 2
        # 第一行应该是时间最早的
        assert df.iloc[0]["start_time"] == base.isoformat()

    def test_dataframe_columns(self):
        """返回的DataFrame包含所有必要列"""
        event = ContactEvent(
            device_a="AA:BB:CC:DD:EE:01",
            device_b="AA:BB:CC:DD:EE:02",
            ap_mac="AP:01:02:03:04:05",
            location="门诊大厅",
            start_time=datetime(2024, 1, 1, 8, 0),
            end_time=datetime(2024, 1, 1, 9, 0),
            duration_minutes=60.0,
        )
        df = contacts_to_dataframe([event])
        expected_cols = ["device_a", "device_b", "ap_mac", "location", "start_time", "end_time", "duration_minutes"]
        for col in expected_cols:
            assert col in df.columns
