"""
单元测试：AP日志解析器

测试 APLogParser 类的 CSV/JSON/DataFrame 解析功能、
字段自动检测、标准化输出等功能。
"""

import json
import pytest
import pandas as pd
from datetime import datetime

# 导入被测试模块
import sys
sys.path.insert(0, "src")

from ap_log_parser import APLogParser, KNOWN_FORMAT_MAPPINGS, STANDARD_FIELDS


class TestCsvParsing:
    """测试 CSV 解析功能"""

    def test_parse_csv_basic(self, tmp_path):
        """测试基本 CSV 解析"""
        csv_content = """ap_mac,device_mac,location,associate_time,disassociate_time
AA:BB:CC:DD:EE:01,11:22:33:44:55:01,门诊大厅,2024-01-01 08:00:00,2024-01-01 10:00:00
AA:BB:CC:DD:EE:01,11:22:33:44:55:02,门诊大厅,2024-01-01 09:00:00,2024-01-01 11:00:00"""
        csv_file = tmp_path / "test.csv"
        csv_file.write_text(csv_content, encoding="utf-8")

        parser = APLogParser()
        df = parser.parse_csv(str(csv_file))

        assert len(df) == 2
        assert "ap_mac" in df.columns
        assert "device_mac" in df.columns

    def test_parse_csv_with_device_type(self, tmp_path):
        """测试带 device_type 字段的 CSV 解析"""
        csv_content = """ap_mac,device_mac,device_type,location,associate_time,disassociate_time
AA:BB:CC:DD:EE:01,11:22:33:44:55:01,患者,门诊大厅,2024-01-01 08:00:00,2024-01-01 10:00:00"""
        csv_file = tmp_path / "test.csv"
        csv_file.write_text(csv_content, encoding="utf-8")

        parser = APLogParser()
        df = parser.parse_csv(str(csv_file))

        assert "device_type" in df.columns
        assert df.loc[0, "device_type"] == "患者"

    def test_parse_csv_file_not_found(self):
        """测试文件不存在时抛出 FileNotFoundError"""
        parser = APLogParser()
        with pytest.raises(FileNotFoundError):
            parser.parse_csv("nonexistent_file.csv")

    def test_parse_csv_tab_delimiter(self, tmp_path):
        """测试 Tab 分隔符 CSV 解析"""
        csv_content = """ap_mac\tdevice_mac\tlocation\tassociate_time\tdisassociate_time
AA:BB:CC:DD:EE:01\t11:22:33:44:55:01\t门诊大厅\t2024-01-01 08:00:00\t2024-01-01 10:00:00"""
        csv_file = tmp_path / "test.tsv"
        csv_file.write_text(csv_content, encoding="utf-8")

        parser = APLogParser()
        df = parser.parse_csv(str(csv_file))

        assert len(df) == 1

    def test_parse_csv_gbk_encoding(self, tmp_path):
        """测试 GBK 编码 CSV 解析"""
        csv_content = """ap_mac,device_mac,location,associate_time,disassociate_time
AA:BB:CC:DD:EE:01,11:22:33:44:55:01,门诊大厅,2024-01-01 08:00:00,2024-01-01 10:00:00"""
        csv_file = tmp_path / "test_gbk.csv"
        csv_file.write_text(csv_content, encoding="gbk")

        parser = APLogParser()
        df = parser.parse_csv(str(csv_file), encoding="gbk")

        assert len(df) == 1


class TestJsonParsing:
    """测试 JSON 解析功能"""

    def test_parse_json_list_format(self, tmp_path):
        """测试 JSON 数组格式解析"""
        json_content = json.dumps([
            {
                "ap_mac": "AA:BB:CC:DD:EE:01",
                "device_mac": "11:22:33:44:55:01",
                "location": "门诊大厅",
                "associate_time": "2024-01-01 08:00:00",
                "disassociate_time": "2024-01-01 10:00:00"
            }
        ])
        json_file = tmp_path / "test.json"
        json_file.write_text(json_content, encoding="utf-8")

        parser = APLogParser()
        df = parser.parse_json(str(json_file))

        assert len(df) == 1
        assert df.loc[0, "ap_mac"] == "AA:BB:CC:DD:EE:01"

    def test_parse_json_object_format(self, tmp_path):
        """测试 JSON 对象格式解析（包含 data 键）"""
        json_content = json.dumps({
            "data": [
                {
                    "ap_mac": "AA:BB:CC:DD:EE:01",
                    "device_mac": "11:22:33:44:55:01",
                    "location": "门诊大厅",
                    "associate_time": "2024-01-01 08:00:00",
                    "disassociate_time": "2024-01-01 10:00:00"
                }
            ]
        })
        json_file = tmp_path / "test.json"
        json_file.write_text(json_content, encoding="utf-8")

        parser = APLogParser()
        df = parser.parse_json(str(json_file))

        assert len(df) == 1

    def test_parse_json_file_not_found(self):
        """测试 JSON 文件不存在时抛出异常"""
        parser = APLogParser()
        with pytest.raises(FileNotFoundError):
            parser.parse_json("nonexistent_file.json")


class TestDataFrameParsing:
    """测试 DataFrame 解析功能"""

    def test_parse_dataframe_basic(self):
        """测试基本 DataFrame 解析"""
        df = pd.DataFrame({
            "ap_mac": ["AA:BB:CC:DD:EE:01"],
            "device_mac": ["11:22:33:44:55:01"],
            "location": ["门诊大厅"],
            "associate_time": ["2024-01-01 08:00:00"],
            "disassociate_time": ["2024-01-01 10:00:00"]
        })

        parser = APLogParser()
        result = parser.parse_dataframe(df)

        assert len(result) == 1
        assert "ap_mac" in result.columns

    def test_parse_dataframe_empty(self):
        """测试空 DataFrame 抛出异常"""
        df = pd.DataFrame()

        parser = APLogParser()
        with pytest.raises(ValueError, match="DataFrame为空"):
            parser.parse_dataframe(df)


class TestAutoDetectFields:
    """测试字段自动检测功能"""

    def test_detect_generic_format(self):
        """测试检测通用格式"""
        df = pd.DataFrame({
            "ap_mac": ["AA:BB:CC:DD:EE:01"],
            "device_mac": ["11:22:33:44:55:01"],
            "location": ["门诊大厅"],
            "associate_time": ["2024-01-01 08:00:00"],
            "disassociate_time": ["2024-01-01 10:00:00"]
        })

        parser = APLogParser()
        mapping = parser.auto_detect_fields(df)

        assert "ap_mac" in mapping
        assert "device_mac" in mapping
        assert "associate_time" in mapping

    def test_detect_ruijie_format(self):
        """测试检测锐捷格式"""
        df = pd.DataFrame({
            "ap-mac": ["AA:BB:CC:DD:EE:01"],
            "client-mac": ["11:22:33:44:55:01"],
            "location": ["门诊大厅"],
            "assoc-time": ["2024-01-01 08:00:00"],
            "disassoc-time": ["2024-01-01 10:00:00"]
        })

        parser = APLogParser()
        mapping = parser.auto_detect_fields(df)

        assert parser.detected_format == "ruijie"
        assert "ap_mac" in mapping

    def test_detect_huawei_format(self):
        """测试检测华为格式"""
        df = pd.DataFrame({
            "ap-id": ["AA:BB:CC:DD:EE:01"],
            "sta-mac": ["11:22:33:44:55:01"],
            "ap-name": ["门诊大厅"],
            "assoc-time": ["2024-01-01 08:00:00"],
            "last-disassoc-time": ["2024-01-01 10:00:00"]
        })

        parser = APLogParser()
        parser.auto_detect_fields(df)

        assert parser.detected_format == "huawei"

    def test_detect_h3c_format(self):
        """测试检测 H3C 格式"""
        df = pd.DataFrame({
            "ap-mac": ["AA:BB:CC:DD:EE:01"],
            "client-mac": ["11:22:33:44:55:01"],
            "ap-name": ["门诊大厅"],
            "assocbegin": ["2024-01-01 08:00:00"],
            "assocend": ["2024-01-01 10:00:00"]
        })

        parser = APLogParser()
        parser.auto_detect_fields(df)

        assert parser.detected_format == "h3c"

    def test_detect_aruba_format(self):
        """测试检测 Aruba 格式"""
        df = pd.DataFrame({
            "ap-name": ["AA:BB:CC:DD:EE:01"],
            "client-mac": ["11:22:33:44:55:01"],
            "ssid": ["门诊大厅"],
            "assoc_time": ["2024-01-01 08:00:00"],
            "disassoc_time": ["2024-01-01 10:00:00"]
        })

        parser = APLogParser()
        parser.auto_detect_fields(df)

        assert parser.detected_format == "aruba"

    def test_unknown_format(self):
        """测试未知格式使用模糊匹配"""
        df = pd.DataFrame({
            "AP_MAC_ADDRESS": ["AA:BB:CC:DD:EE:01"],
            "DEVICE_MAC_ADDRESS": ["11:22:33:44:55:01"],
            "LOCATION_NAME": ["门诊大厅"],
            "START_TIME": ["2024-01-01 08:00:00"],
            "END_TIME": ["2024-01-01 10:00:00"]
        })

        parser = APLogParser()
        mapping = parser.auto_detect_fields(df)

        assert parser.detected_format == "unknown"
        # 模糊匹配应该能识别至少部分字段
        assert len(mapping) >= 2


class TestNormalize:
    """测试标准化输出功能"""

    def test_standard_fields_present(self):
        """测试输出包含所有标准字段"""
        df = pd.DataFrame({
            "ap_mac": ["AA:BB:CC:DD:EE:01"],
            "device_mac": ["11:22:33:44:55:01"],
            "location": ["门诊大厅"],
            "associate_time": ["2024-01-01 08:00:00"],
            "disassociate_time": ["2024-01-01 10:00:00"]
        })

        parser = APLogParser()
        result = parser.parse_dataframe(df)

        for field in STANDARD_FIELDS:
            assert field in result.columns, f"缺少标准字段: {field}"

    def test_device_type_default(self):
        """测试 device_type 缺失时使用默认值"""
        df = pd.DataFrame({
            "ap_mac": ["AA:BB:CC:DD:EE:01"],
            "device_mac": ["11:22:33:44:55:01"],
            "location": ["门诊大厅"],
            "associate_time": ["2024-01-01 08:00:00"],
            "disassociate_time": ["2024-01-01 10:00:00"]
        })

        parser = APLogParser()
        result = parser.parse_dataframe(df)

        # device_type 应该被填充为默认值 "未知"
        assert result.loc[0, "device_type"] == "未知"

    def test_datetime_parsing(self):
        """测试日期时间解析"""
        df = pd.DataFrame({
            "ap_mac": ["AA:BB:CC:DD:EE:01"],
            "device_mac": ["11:22:33:44:55:01"],
            "location": ["门诊大厅"],
            "associate_time": ["2024-01-01 08:00:00"],
            "disassociate_time": ["2024-01-01 10:00:00"]
        })

        parser = APLogParser()
        result = parser.parse_dataframe(df)

        # associate_time 应该是 datetime 类型
        assert isinstance(result.loc[0, "associate_time"], datetime)

    def test_datetime_iso_format(self):
        """测试 ISO 格式日期时间解析"""
        df = pd.DataFrame({
            "ap_mac": ["AA:BB:CC:DD:EE:01"],
            "device_mac": ["11:22:33:44:55:01"],
            "location": ["门诊大厅"],
            "associate_time": ["2024-01-01T08:00:00"],
            "disassociate_time": ["2024-01-01T10:00:00"]
        })

        parser = APLogParser()
        result = parser.parse_dataframe(df)

        assert isinstance(result.loc[0, "associate_time"], datetime)

    def test_sorting_by_device_and_time(self):
        """测试结果按设备MAC和时间排序"""
        df = pd.DataFrame({
            "ap_mac": ["AA:BB:CC:DD:EE:01", "AA:BB:CC:DD:EE:01"],
            "device_mac": ["11:22:33:44:55:02", "11:22:33:44:55:01"],
            "location": ["门诊大厅", "门诊大厅"],
            "associate_time": ["2024-01-01 10:00:00", "2024-01-01 08:00:00"],
            "disassociate_time": ["2024-01-01 12:00:00", "2024-01-01 10:00:00"]
        })

        parser = APLogParser()
        result = parser.parse_dataframe(df)

        # 第一条应该是 device_mac 较小的
        assert result.loc[0, "device_mac"] == "11:22:33:44:55:01"


class TestGetFormatInfo:
    """测试格式信息获取"""

    def test_get_format_info_after_parse(self):
        """测试解析后获取格式信息"""
        df = pd.DataFrame({
            "ap_mac": ["AA:BB:CC:DD:EE:01"],
            "device_mac": ["11:22:33:44:55:01"],
            "location": ["门诊大厅"],
            "associate_time": ["2024-01-01 08:00:00"],
            "disassociate_time": ["2024-01-01 10:00:00"]
        })

        parser = APLogParser()
        parser.parse_dataframe(df)

        info = parser.get_format_info()

        assert "detected_format" in info
        assert "field_mapping" in info
        assert isinstance(info["field_mapping"], dict)


class TestKnownFormats:
    """测试已知格式映射完整性"""

    def test_all_known_formats_have_required_fields(self):
        """测试所有已知格式都定义了必需字段"""
        required_fields = ["ap_mac", "device_mac", "associate_time", "disassociate_time"]

        for format_name, mapping in KNOWN_FORMAT_MAPPINGS.items():
            for field in required_fields:
                assert field in mapping, f"格式 {format_name} 缺少必需字段 {field}"

    def test_generic_format_is_last(self):
        """测试通用格式是最后的兜底选项"""
        format_names = list(KNOWN_FORMAT_MAPPINGS.keys())
        assert format_names[-1] == "generic"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])