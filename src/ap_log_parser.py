"""
AP Log Parser - AP日志解析器

支持读取多种格式的AP日志（CSV、JSON），自动检测字段映射，
将不同格式统一为标准DataFrame。支持Ruijie/Huawei/H3C等常见AP日志格式。
"""

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Optional

import pandas as pd


# 常见AP日志格式的字段映射
KNOWN_FORMAT_MAPPINGS = {
    # 锐捷AP日志格式
    "ruijie": {
        "ap_mac": ["ap-mac", "ap_mac", "apmac", "APMAC", "AccessPointMAC"],
        "device_mac": ["client-mac", "user-mac", "device_mac", "clientmac", "usermac", "ClientMAC", "UserMAC"],
        "location": ["location", "ap-location", "location-name", "ap_name", "ssid", "Location"],
        "associate_time": ["assoc-time", "assoc_time", "start-time", "start_time", "login-time", "AssociateTime"],
        "disassociate_time": ["disassoc-time", "disassoc_time", "end-time", "end_time", "logout-time", "LeaveTime"],
        "device_type": ["device-type", "device_type", "usertype", "user-type", "DeviceType"],
    },
    # 华为AP日志格式
    "huawei": {
        "ap_mac": ["ap-id", "ap_mac", "apmac", "APMac", "bf_entry_name"],
        "device_mac": ["sta-mac", "user-mac", "stamac", "STAMAC", "user_mac"],
        "location": ["ap-name", "ap_name", "location", "ssid", "APName"],
        "associate_time": ["assoc-time", "assoc_time", "start-time", "start_time", "first-assoc-time"],
        "disassociate_time": ["disassoc-time", "disassoc_time", "end-time", "end_time", "last-disassoc-time"],
        "device_type": ["device-type", "device_type", "user-type", "terminal-type", "TerminalType"],
    },
    # H3C AP日志格式
    "h3c": {
        "ap_mac": ["ap-mac", "ap_mac", "apmac", "APAddress", "wlan_ap"],
        "device_mac": ["client-mac", "user-mac", "device_mac", "clientmac", "usermac", "StationAddress"],
        "location": ["ap-name", "ap_name", "location", "ssid", "ESSID"],
        "associate_time": ["assoc-time", "assoc_time", "start-time", "start_time", "assocbegin"],
        "disassociate_time": ["disassoc-time", "disassoc_time", "end-time", "end_time", "assocend"],
        "device_type": ["device-type", "device_type", "user-type", "terminal-type", "DeviceType"],
    },
    # Aruba AP日志格式
    "aruba": {
        "ap_mac": ["ap-name", "ap_mac", "apmac", "aos-ap-name", "ap_macaddr"],
        "device_mac": ["client-mac", "user-mac", "station_mac", "clientmac", "sta_mac", "StationMAC"],
        "location": ["ap-group", "location", "ssid", "ap_location", "Floor"],
        "associate_time": ["assoc_time", "start-time", "assoc_time", "auth_time"],
        "disassociate_time": ["disassoc_time", "end-time", "disassoc_time", "leave_time"],
        "device_type": ["device-type", "device_category", "os-type", "client_type"],
    },
    # 通用CSV格式（默认格式）
    "generic": {
        "ap_mac": ["ap_mac", "apmac", "APMAC", "AccessPointMAC"],
        "device_mac": ["device_mac", "devicemac", "DEVICEMAC", "ClientMAC", "user_mac"],
        "location": ["location", "Location", "ssid", "ap_name", "APName"],
        "associate_time": ["associate_time", "associate_time", "assoc_time", "start_time", "AssociateTime"],
        "disassociate_time": ["disassociate_time", "disassociate_time", "disassoc_time", "end_time", "LeaveTime"],
        "device_type": ["device_type", "device_type", "DeviceType", "user_type"],
    },
}

# 标准输出字段
STANDARD_FIELDS = ["ap_mac", "device_mac", "device_type", "location", "associate_time", "disassociate_time"]

# 日期时间格式列表（按优先级尝试解析）
DATETIME_FORMATS = [
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%dT%H:%M:%S",
    "%Y-%m-%dT%H:%M:%S.%f",
    "%Y-%m-%dT%H:%M:%S.%fZ",
    "%Y/%m/%d %H:%M:%S",
    "%Y/%m/%d %H:%M:%S.%f",
    "%d/%m/%Y %H:%M:%S",
    "%d-%m-%Y %H:%M:%S",
    "%Y-%m-%d %H:%M:%S.%f",
    "%Y%m%d%H%M%S",
]


class APLogParser:
    """AP日志解析器

    支持解析多种格式的AP日志文件，自动检测字段映射，
    统一输出标准格式的DataFrame。

    Attributes:
        detected_format: 检测到的日志格式名称
        field_mapping: 当前使用的字段映射字典
    """

    def __init__(self):
        self.detected_format: Optional[str] = None
        self.field_mapping: dict[str, str] = {}

    def parse_csv(
        self,
        filepath: str,
        encoding: str = "utf-8",
        delimiter: Optional[str] = None,
    ) -> pd.DataFrame:
        """解析CSV格式AP日志

        Args:
            filepath: CSV文件路径
            encoding: 文件编码（默认utf-8）
            delimiter: 分隔符（默认自动检测）

        Returns:
            标准格式的DataFrame

        Raises:
            FileNotFoundError: 文件不存在
            ValueError: 无法解析文件格式
        """
        if not Path(filepath).exists():
            raise FileNotFoundError(f"文件不存在: {filepath}")

        # 自动检测分隔符
        if delimiter is None:
            delimiter = self._detect_csv_delimiter(filepath, encoding)

        # 读取CSV
        try:
            df = pd.read_csv(filepath, encoding=encoding, delimiter=delimiter)
        except Exception as e:
            # 尝试其他编码
            for enc in ["gbk", "gb2312", "latin1"]:
                try:
                    df = pd.read_csv(filepath, encoding=enc, delimiter=delimiter)
                    break
                except Exception:
                    continue
            else:
                raise ValueError(f"无法解析CSV文件: {e}")

        # 自动检测字段映射
        self._detect_field_mapping(df)

        # 标准化
        return self._normalize(df)

    def parse_json(self, filepath: str) -> pd.DataFrame:
        """解析JSON格式AP日志

        Args:
            filepath: JSON文件路径

        Returns:
            标准格式的DataFrame

        Raises:
            FileNotFoundError: 文件不存在
            ValueError: 无法解析JSON格式
        """
        if not Path(filepath).exists():
            raise FileNotFoundError(f"文件不存在: {filepath}")

        try:
            with open(filepath, "r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception as e:
            try:
                with open(filepath, "r", encoding="gbk") as f:
                    data = json.load(f)
            except Exception:
                raise ValueError(f"无法解析JSON文件: {e}")

        # 处理JSON数组或对象
        if isinstance(data, list):
            df = pd.DataFrame(data)
        elif isinstance(data, dict):
            # 尝试找到数据数组
            for key in ["data", "records", "items", "log_entries", "result"]:
                if key in data and isinstance(data[key], list):
                    df = pd.DataFrame(data[key])
                    break
            else:
                # 单条记录
                df = pd.DataFrame([data])
        else:
            raise ValueError("JSON格式不支持")

        # 自动检测字段映射
        self._detect_field_mapping(df)

        # 标准化
        return self._normalize(df)

    def parse_dataframe(self, df: pd.DataFrame) -> pd.DataFrame:
        """解析已有DataFrame

        用于处理已经加载到内存的数据。

        Args:
            df: 原始DataFrame

        Returns:
            标准格式的DataFrame
        """
        if df is None or df.empty:
            raise ValueError("DataFrame为空")

        # 自动检测字段映射
        self._detect_field_mapping(df)

        # 标准化
        return self._normalize(df)

    def auto_detect_fields(self, df: pd.DataFrame) -> dict[str, str]:
        """自动检测字段映射

        遍历已知格式，查找匹配的字段名。

        Args:
            df: 原始DataFrame

        Returns:
            检测到的字段映射字典 {标准字段名: 原始字段名}
        """
        self._detect_field_mapping(df)
        return self.field_mapping.copy()

    def _detect_csv_delimiter(self, filepath: str, encoding: str) -> str:
        """检测CSV分隔符

        Args:
            filepath: 文件路径
            encoding: 编码

        Returns:
            检测到的分隔符
        """
        # 常见分隔符
        delimiters = [",", "\t", ";", "|"]

        try:
            with open(filepath, "r", encoding=encoding) as f:
                first_line = f.readline()

            # 统计各分隔符出现次数
            best_delimiter = ","
            best_count = 0

            for d in delimiters:
                count = first_line.count(d)
                if count > best_count:
                    best_count = count
                    best_delimiter = d

            return best_delimiter
        except Exception:
            return ","

    def _detect_field_mapping(self, df: pd.DataFrame) -> None:
        """检测字段映射

        在已知格式中查找匹配的字段名。

        Args:
            df: 原始DataFrame
        """
        actual_columns = set(df.columns)

        self.detected_format = None
        self.field_mapping = {}

        # 遍历已知格式
        for format_name, mapping in KNOWN_FORMAT_MAPPINGS.items():
            found_mapping = {}
            all_found = True

            # 检查每个标准字段
            for std_field, possible_names in mapping.items():
                matched = None
                for name in possible_names:
                    if name in actual_columns:
                        matched = name
                        break
                if matched:
                    found_mapping[std_field] = matched
                else:
                    # 对于非必须字段，可以跳过
                    if std_field in ["device_type"]:
                        continue
                    all_found = False
                    break

            if all_found or len(found_mapping) >= 4:  # 至少匹配4个字段
                self.detected_format = format_name
                self.field_mapping = found_mapping
                return

        # 未匹配到已知格式，使用通用检测
        self.detected_format = "unknown"
        self.field_mapping = self._fuzzy_match_fields(df.columns.tolist())

    def _fuzzy_match_fields(self, columns: list[str]) -> dict[str, str]:
        """模糊匹配字段

        当未匹配到已知格式时，使用模糊规则匹配字段。

        Args:
            columns: 原始列名列表

        Returns:
            字段映射字典
        """
        mapping = {}

        for col in columns:
            col_lower = col.lower()

            # ap_mac
            if "ap" in col_lower and "mac" in col_lower:
                mapping["ap_mac"] = col
            elif "accesspoint" in col_lower:
                mapping["ap_mac"] = col

            # device_mac
            elif "device" in col_lower and "mac" in col_lower:
                mapping["device_mac"] = col
            elif "client" in col_lower and "mac" in col_lower:
                mapping["device_mac"] = col
            elif "user" in col_lower and "mac" in col_lower:
                mapping["device_mac"] = col
            elif "sta" in col_lower and "mac" in col_lower:
                mapping["device_mac"] = col

            # location
            elif "location" in col_lower:
                mapping["location"] = col
            elif "ssid" in col_lower:
                mapping["location"] = col
            elif "ap_name" in col_lower or "apname" in col_lower:
                mapping["location"] = col

            # associate_time
            elif "assoc" in col_lower and "time" in col_lower:
                if "dis" not in col_lower:
                    mapping["associate_time"] = col
            elif "start" in col_lower and "time" in col_lower:
                mapping["associate_time"] = col
            elif "login" in col_lower and "time" in col_lower:
                mapping["associate_time"] = col

            # disassociate_time
            elif "disassoc" in col_lower or "dis-assoc" in col_lower:
                mapping["disassociate_time"] = col
            elif "end" in col_lower and "time" in col_lower:
                mapping["disassociate_time"] = col
            elif "logout" in col_lower and "time" in col_lower:
                mapping["disassociate_time"] = col
            elif "leave" in col_lower and "time" in col_lower:
                mapping["disassociate_time"] = col

            # device_type
            elif "device" in col_lower and "type" in col_lower:
                mapping["device_type"] = col
            elif "user" in col_lower and "type" in col_lower:
                mapping["device_type"] = col

        return mapping

    def _normalize(self, df: pd.DataFrame) -> pd.DataFrame:
        """标准化DataFrame

        将原始DataFrame转换为标准格式。

        Args:
            df: 原始DataFrame

        Returns:
            标准格式DataFrame
        """
        result = pd.DataFrame()

        # 字段映射转换
        for std_field, original_field in self.field_mapping.items():
            if original_field in df.columns:
                result[std_field] = df[original_field]

        # 确保必需字段存在
        for field in STANDARD_FIELDS:
            if field not in result.columns:
                if field == "device_type":
                    # 默认设为"未知"
                    result[field] = "未知"
                else:
                    result[field] = None

        # 解析日期时间
        result = self._parse_datetimes(result)

        # 排序
        result = result.sort_values(["device_mac", "associate_time"]).reset_index(drop=True)

        return result

    def _parse_datetimes(self, df: pd.DataFrame) -> pd.DataFrame:
        """解析日期时间字段

        尝试多种日期格式解析。

        Args:
            df: 包含日期时间字符串的DataFrame

        Returns:
            日期时间已解析的DataFrame
        """
        for col in ["associate_time", "disassociate_time"]:
            if col in df.columns:
                # 先确保是字符串
                df[col] = df[col].astype(str).replace("nan", "")

                # 尝试解析
                parsed = []
                for val in df[col]:
                    if not val or val == "":
                        parsed.append(None)
                        continue

                    dt = self._parse_single_datetime(val)
                    parsed.append(dt)

                df[col] = parsed

        return df

    def _parse_single_datetime(self, value: str) -> Optional[datetime]:
        """解析单个日期时间字符串

        Args:
            value: 日期时间字符串

        Returns:
            datetime对象，解析失败返回None
        """
        if not value:
            return None

        # 去除空白
        value = value.strip()

        # 尝试标准格式
        for fmt in DATETIME_FORMATS:
            try:
                return datetime.strptime(value, fmt)
            except ValueError:
                continue

        # 尝试ISO格式（含时区）
        iso_match = re.match(r"(.+?)(?:[+-]\d{2}:?\d{2}|Z)?$", value)
        if iso_match:
            try:
                return datetime.fromisoformat(iso_match.group(1))
            except ValueError:
                pass

        return None

    def get_format_info(self) -> dict[str, str]:
        """获取检测到的格式信息

        Returns:
            包含格式名称和字段映射的字典
        """
        return {
            "detected_format": self.detected_format or "unknown",
            "field_mapping": self.field_mapping.copy(),
        }
