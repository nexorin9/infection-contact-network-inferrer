"""
单元测试：Mock AP日志生成器

测试 generate_ap_log() 函数的输出格式、参数验证和必要字段。
"""

import pytest
from datetime import datetime

# 导入被测试模块
import sys
sys.path.insert(0, "src")

from mock_ap_log_generator import (
    generate_ap_log,
    generate_mac,
    generate_ap_macs,
    generate_device_macs,
    generate_time_windows,
    save_to_csv,
    HOSPITAL_LOCATIONS,
)


class TestGenerateMac:
    """测试 generate_mac 函数"""

    def test_generate_mac_format(self):
        """测试MAC地址格式是否正确（XX:XX:XX:XX:XX:XX）"""
        mac = generate_mac()
        parts = mac.split(":")
        assert len(parts) == 6, "MAC地址应有6个字节"
        for part in parts:
            assert len(part) == 2, "每个字节应为2个十六进制字符"
            assert all(c in "0123456789ABCDEF" for c in part), "应为有效的十六进制字符"

    def test_generate_mac_randomness(self):
        """测试生成的MAC地址具有随机性"""
        macs = [generate_mac() for _ in range(100)]
        unique_macs = set(macs)
        assert len(unique_macs) > 90, "MAC地址应有足够的随机性"


class TestGenerateApMacs:
    """测试 generate_ap_macs 函数"""

    def test_count(self):
        """测试生成指定数量的AP MAC地址"""
        ap_macs = generate_ap_macs(10)
        assert len(ap_macs) == 10

    def test_unique(self):
        """测试AP MAC地址唯一性"""
        ap_macs = generate_ap_macs(50)
        assert len(set(ap_macs)) == 50


class TestGenerateDeviceMacs:
    """测试 generate_device_macs 函数"""

    def test_count(self):
        """测试生成指定数量的设备MAC地址"""
        device_macs = generate_device_macs(20)
        assert len(device_macs) == 20

    def test_unique(self):
        """测试设备MAC地址唯一性"""
        device_macs = generate_device_macs(100)
        assert len(set(device_macs)) == 100


class TestGenerateTimeWindows:
    """测试 generate_time_windows 函数"""

    def test_basic_generation(self):
        """测试基本时间窗口生成"""
        start = datetime(2024, 1, 1, 8, 0, 0)
        end = datetime(2024, 1, 1, 18, 0, 0)
        windows = generate_time_windows(start, end, overlap_rate=0.5, seed=42)
        assert len(windows) > 0
        for ws, we in windows:
            assert ws < we, "开始时间应早于结束时间"
            assert start <= ws <= end, "时间窗口应在指定范围内"
            assert start <= we <= end, "时间窗口应在指定范围内"

    def test_invalid_time_range(self):
        """测试无效时间范围（结束早于开始）"""
        start = datetime(2024, 1, 1, 18, 0, 0)
        end = datetime(2024, 1, 1, 8, 0, 0)
        with pytest.raises(ValueError, match="end_time must be after start_time"):
            generate_time_windows(start, end, overlap_rate=0.5)


class TestGenerateApLog:
    """测试 generate_ap_log 主函数"""

    def test_output_is_dataframe(self):
        """测试输出是 pandas DataFrame"""
        import pandas as pd
        df = generate_ap_log(n_devices=10, n_aps=3, seed=42)
        assert isinstance(df, pd.DataFrame)

    def test_required_columns_exist(self):
        """测试输出 DataFrame 包含所有必要字段"""
        df = generate_ap_log(n_devices=10, n_aps=3, seed=42)
        required_columns = [
            "ap_mac",
            "device_mac",
            "location",
            "associate_time",
            "disassociate_time",
            "device_type",
        ]
        for col in required_columns:
            assert col in df.columns, f"缺少必要字段: {col}"

    def test_n_devices_positive(self):
        """测试 n_devices 必须为正数"""
        with pytest.raises(ValueError, match="n_devices must be positive"):
            generate_ap_log(n_devices=0)

    def test_n_aps_positive(self):
        """测试 n_aps 必须为正数"""
        with pytest.raises(ValueError, match="n_aps must be positive"):
            generate_ap_log(n_aps=0)

    def test_time_range_hours_positive(self):
        """测试 time_range_hours 必须为正数"""
        with pytest.raises(ValueError, match="time_range_hours must be positive"):
            generate_ap_log(time_range_hours=0)

    def test_overlap_rate_bounds(self):
        """测试 overlap_rate 必须在 0.0-1.0 范围内"""
        with pytest.raises(ValueError, match="overlap_rate must be between 0.0 and 1.0"):
            generate_ap_log(overlap_rate=-0.1)
        with pytest.raises(ValueError, match="overlap_rate must be between 0.0 and 1.0"):
            generate_ap_log(overlap_rate=1.5)

    def test_overlap_rate_valid_values(self):
        """测试 overlap_rate 有效值可以正常工作"""
        for rate in [0.0, 0.25, 0.5, 0.75, 1.0]:
            df = generate_ap_log(n_devices=10, n_aps=3, overlap_rate=rate, seed=42)
            assert len(df) > 0, f"overlap_rate={rate} 应生成数据"

    def test_device_count_in_output(self):
        """测试输出中设备数量正确（每个设备至少1条记录）"""
        n_devices = 50
        df = generate_ap_log(n_devices=n_devices, n_aps=5, seed=42)
        unique_devices = df["device_mac"].nunique()
        assert unique_devices == n_devices, f"应有 {n_devices} 个不同设备"

    def test_ap_count_in_output(self):
        """测试输出中AP数量正确（不超过配置的AP数量）"""
        n_aps = 5
        df = generate_ap_log(n_devices=20, n_aps=n_aps, seed=42)
        unique_aps = df["ap_mac"].nunique()
        assert unique_aps <= n_aps, f"AP数量不应超过 {n_aps}"

    def test_location_valid(self):
        """测试位置字段在有效值列表中"""
        df = generate_ap_log(n_devices=10, n_aps=3, seed=42)
        locations = df["location"].unique()
        for loc in locations:
            assert loc in HOSPITAL_LOCATIONS, f"位置 '{loc}' 不在有效列表中"

    def test_time_ordering(self):
        """测试每条记录的关联时间早于断联时间"""
        df = generate_ap_log(n_devices=10, n_aps=3, seed=42)
        for _, row in df.iterrows():
            assoc = datetime.fromisoformat(row["associate_time"])
            disassoc = datetime.fromisoformat(row["disassociate_time"])
            assert assoc < disassoc, "关联时间应早于断联时间"

    def test_device_type_values(self):
        """测试设备类型只能是'患者'或'医护'"""
        df = generate_ap_log(n_devices=30, n_aps=5, seed=42)
        device_types = df["device_type"].unique()
        for dt in device_types:
            assert dt in ["患者", "医护"], f"设备类型应为'患者'或'医护'，实际为'{dt}'"

    def test_patient_ratio(self):
        """测试患者设备比例约为30%"""
        n_devices = 100
        df = generate_ap_log(n_devices=n_devices, n_aps=10, seed=42)
        patients = df[df["device_type"] == "患者"]["device_mac"].nunique()
        # 允许一些误差，因为每个设备可能连接多个AP
        assert 25 <= patients <= 35, f"患者数量应在25-35之间，实际为{patients}"

    def test_reproducibility_with_seed(self):
        """测试相同seed产生相同数据"""
        df1 = generate_ap_log(n_devices=20, n_aps=3, seed=12345)
        df2 = generate_ap_log(n_devices=20, n_aps=3, seed=12345)
        assert df1.equals(df2), "相同seed应产生相同数据"

    def test_custom_start_time(self):
        """测试自定义开始时间"""
        custom_start = datetime(2024, 6, 1, 6, 0, 0)
        df = generate_ap_log(
            n_devices=10,
            n_aps=3,
            start_time=custom_start,
            seed=42
        )
        min_time = df["associate_time"].min()
        assert min_time >= "2024-06-01", "关联时间不应早于开始时间"

    def test_time_range_hours(self):
        """测试时间范围参数"""
        hours = 12
        df = generate_ap_log(n_devices=10, n_aps=3, time_range_hours=hours, seed=42)
        min_time = datetime.fromisoformat(df["associate_time"].min())
        max_time = datetime.fromisoformat(df["disassociate_time"].max())
        actual_hours = (max_time - min_time).total_seconds() / 3600
        assert actual_hours <= hours + 1, f"时间范围应不超过 {hours} 小时"

    def test_output_not_empty(self):
        """测试生成的数据不为空"""
        df = generate_ap_log(n_devices=10, n_aps=3, seed=42)
        assert len(df) > 0, "生成的DataFrame不应为空"

    def test_record_count_reasonable(self):
        """测试记录数量在合理范围内（每个设备1-3条记录）"""
        n_devices = 50
        n_aps = 10
        df = generate_ap_log(n_devices=n_devices, n_aps=n_aps, seed=42)
        # 每个设备1-3个连接，每个连接1条记录
        # 所以总记录数应在 n_devices * [1,3] 范围内
        expected_min = n_devices * 1
        expected_max = n_devices * 3
        assert expected_min <= len(df) <= expected_max, \
            f"记录数应在 {expected_min}-{expected_max} 之间，实际为 {len(df)}"


class TestSaveToCsv:
    """测试 save_to_csv 函数"""

    def test_save_to_csv(self, tmp_path):
        """测试CSV保存功能"""
        import pandas as pd
        df = generate_ap_log(n_devices=5, n_aps=2, seed=42)
        csv_path = tmp_path / "test_output.csv"
        save_to_csv(df, str(csv_path))
        assert csv_path.exists(), "CSV文件应被创建"

        # 验证读取内容
        df_read = pd.read_csv(csv_path)
        assert len(df_read) == len(df), "读取的记录数应一致"

    def test_csv_contains_required_columns(self, tmp_path):
        """测试保存的CSV包含所有必要字段"""
        df = generate_ap_log(n_devices=5, n_aps=2, seed=42)
        csv_path = tmp_path / "test_output.csv"
        save_to_csv(df, str(csv_path))

        import pandas as pd
        df_read = pd.read_csv(csv_path)
        required_columns = [
            "ap_mac",
            "device_mac",
            "location",
            "associate_time",
            "disassociate_time",
            "device_type",
        ]
        for col in required_columns:
            assert col in df_read.columns, f"CSV缺少字段: {col}"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])