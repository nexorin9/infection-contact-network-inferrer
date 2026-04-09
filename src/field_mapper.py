"""
Field Mapper - 字段映射配置管理

支持通过 YAML 配置文件定义字段映射规则，
允许用户适配不同厂商AP日志。
"""

import yaml
from pathlib import Path
from typing import Optional

import pandas as pd


class FieldMapper:
    """字段映射配置管理器

    加载 YAML 配置文件，定义字段映射规则，
    支持字段重命名、缺失字段默认值、日期格式配置。

    Attributes:
        config: 当前加载的配置字典
        field_mapping: 字段映射字典 {标准字段名: 原始字段名}
        defaults: 缺失字段默认值配置
        datetime_formats: 日期格式列表
    """

    def __init__(self, config_path: Optional[str] = None):
        """初始化字段映射器

        Args:
            config_path: YAML配置文件路径，如果为None则使用默认配置
        """
        self.config: dict = {}
        self.field_mapping: dict[str, list[str]] = {}
        self.defaults: dict[str, str] = {}
        self.datetime_formats: list[str] = []

        if config_path:
            self.load_config(config_path)
        else:
            self._load_default_config()

    def load_config(self, config_path: str) -> None:
        """加载 YAML 配置文件

        Args:
            config_path: YAML配置文件路径

        Raises:
            FileNotFoundError: 配置文件不存在
            yaml.YAMLError: YAML格式错误
        """
        path = Path(config_path)
        if not path.exists():
            raise FileNotFoundError(f"配置文件不存在: {config_path}")

        with open(path, "r", encoding="utf-8") as f:
            self.config = yaml.safe_load(f)

        self._parse_config()

    def _load_default_config(self) -> None:
        """加载默认配置"""
        # 默认字段映射配置
        self.config = {
            "field_mapping": {
                "ap_mac": ["ap_mac", "apmac", "APMAC", "AccessPointMAC", "ap-mac"],
                "device_mac": ["device_mac", "devicemac", "DEVICEMAC", "client_mac", "user_mac"],
                "device_type": ["device_type", "device_type", "DeviceType", "user_type", "device-type"],
                "location": ["location", "Location", "ssid", "ap_name", "APName", "ap-name"],
                "associate_time": ["associate_time", "assoc_time", "start_time", "AssociateTime", "assoc-time"],
                "disassociate_time": ["disassociate_time", "disassoc_time", "end_time", "LeaveTime", "disassoc-time"],
            },
            "defaults": {
                "device_type": "未知",
            },
            "datetime_formats": [
                "%Y-%m-%d %H:%M:%S",
                "%Y-%m-%dT%H:%M:%S",
                "%Y-%m-%dT%H:%M:%S.%f",
                "%Y-%m-%dT%H:%M:%S.%fZ",
                "%Y/%m/%d %H:%M:%S",
                "%Y/%m/%d %H:%M:%S.%f",
                "%d/%m/%Y %H:%M:%S",
                "%d-%m-%Y %H:%M:%S",
                "%Y%m%d%H%M%S",
            ],
            "standard_fields": ["ap_mac", "device_mac", "device_type", "location", "associate_time", "disassociate_time"],
        }
        self._parse_config()

    def _parse_config(self) -> None:
        """解析配置字典，提取字段映射、默认值和日期格式"""
        if "field_mapping" in self.config:
            self.field_mapping = self.config["field_mapping"]

        if "defaults" in self.config:
            self.defaults = self.config["defaults"]

        if "datetime_formats" in self.config:
            self.datetime_formats = self.config["datetime_formats"]

    def apply_mapping(self, df: pd.DataFrame) -> pd.DataFrame:
        """应用字段映射，将原始DataFrame转换为标准格式

        Args:
            df: 原始DataFrame

        Returns:
            标准格式DataFrame
        """
        result = pd.DataFrame()

        # 获取原始列名
        original_columns = set(df.columns)

        # 遍历标准字段，查找匹配的原始字段
        for std_field, possible_names in self.field_mapping.items():
            matched = None
            for name in possible_names:
                if name in original_columns:
                    matched = name
                    break

            if matched:
                result[std_field] = df[matched]
            elif std_field in self.defaults:
                result[std_field] = self.defaults[std_field]
            else:
                result[std_field] = None

        # 确保标准字段存在
        if "standard_fields" in self.config:
            for field in self.config["standard_fields"]:
                if field not in result.columns:
                    if field in self.defaults:
                        result[field] = self.defaults[field]
                    else:
                        result[field] = None

        return result

    def add_field_mapping(self, standard_field: str, original_fields: list[str]) -> None:
        """添加或更新字段映射

        Args:
            standard_field: 标准字段名
            original_fields: 可能的原始字段名列表
        """
        if "field_mapping" not in self.config:
            self.config["field_mapping"] = {}

        self.config["field_mapping"][standard_field] = original_fields
        self.field_mapping[standard_field] = original_fields

    def set_default(self, field: str, default_value: str) -> None:
        """设置缺失字段默认值

        Args:
            field: 字段名
            default_value: 默认值
        """
        if "defaults" not in self.config:
            self.config["defaults"] = {}

        self.config["defaults"][field] = default_value
        self.defaults[field] = default_value

    def add_datetime_format(self, format_str: str) -> None:
        """添加日期时间格式

        Args:
            format_str: 日期时间格式字符串
        """
        if "datetime_formats" not in self.config:
            self.config["datetime_formats"] = []

        if format_str not in self.config["datetime_formats"]:
            self.config["datetime_formats"].append(format_str)
            self.datetime_formats.append(format_str)

    def save_config(self, output_path: str) -> None:
        """保存配置到YAML文件

        Args:
            output_path: 输出文件路径
        """
        with open(output_path, "w", encoding="utf-8") as f:
            yaml.dump(self.config, f, allow_unicode=True, default_flow_style=False)

    def get_mapping_for_field(self, standard_field: str) -> list[str]:
        """获取指定标准字段的原始字段名列表

        Args:
            standard_field: 标准字段名

        Returns:
            可能的原始字段名列表
        """
        return self.field_mapping.get(standard_field, [])

    def get_all_mappings(self) -> dict[str, list[str]]:
        """获取所有字段映射

        Returns:
            完整字段映射字典
        """
        return self.field_mapping.copy()

    def get_defaults(self) -> dict[str, str]:
        """获取所有默认值配置

        Returns:
            默认值字典
        """
        return self.defaults.copy()

    def get_datetime_formats(self) -> list[str]:
        """获取所有日期时间格式

        Returns:
            日期时间格式列表
        """
        return self.datetime_formats.copy()
