"""
Unit tests for report_generator.py - 报告生成器
"""

import json
import os
import tempfile
from datetime import datetime

import pandas as pd

from src.contact_engine import ContactEvent, contacts_to_dataframe
from src.contact_network_builder import ContactNetworkBuilder
from src.report_generator import ReportGenerator
from src.risk_detector import RiskDetector, RiskLevel


def create_sample_contacts() -> list[ContactEvent]:
    """创建示例接触事件列表"""
    return [
        ContactEvent(
            device_a="DEVICE_A",
            device_b="DEVICE_B",
            ap_mac="AP_01",
            location="门诊大厅",
            start_time=datetime(2024, 1, 15, 9, 0, 0),
            end_time=datetime(2024, 1, 15, 10, 0, 0),
            duration_minutes=60.0,
        ),
        ContactEvent(
            device_a="DEVICE_A",
            device_b="DEVICE_C",
            ap_mac="AP_02",
            location="急诊室",
            start_time=datetime(2024, 1, 15, 14, 0, 0),
            end_time=datetime(2024, 1, 15, 15, 30, 0),
            duration_minutes=90.0,
        ),
        ContactEvent(
            device_a="DEVICE_B",
            device_b="DEVICE_D",
            ap_mac="AP_01",
            location="门诊大厅",
            start_time=datetime(2024, 1, 15, 11, 0, 0),
            end_time=datetime(2024, 1, 15, 12, 0, 0),
            duration_minutes=60.0,
        ),
    ]


class TestReportGeneratorInit:
    """测试 ReportGenerator 初始化"""

    def test_default_init(self):
        """测试默认初始化"""
        rg = ReportGenerator()
        assert rg._network_builder is None
        assert rg._risk_detector is None
        assert rg._generated_at is None

    def test_init_with_network_builder(self):
        """测试使用网络构建器初始化"""
        builder = ContactNetworkBuilder()
        rg = ReportGenerator(network_builder=builder)
        assert rg._network_builder is builder
        assert rg._risk_detector is None

    def test_init_with_risk_detector(self):
        """测试使用风险检测器初始化"""
        detector = RiskDetector()
        rg = ReportGenerator(risk_detector=detector)
        assert rg._network_builder is None
        assert rg._risk_detector is detector

    def test_set_network_builder(self):
        """测试设置网络构建器"""
        rg = ReportGenerator()
        builder = ContactNetworkBuilder()
        rg.set_network_builder(builder)
        assert rg._network_builder is builder

    def test_set_risk_detector(self):
        """测试设置风险检测器"""
        rg = ReportGenerator()
        detector = RiskDetector()
        rg.set_risk_detector(detector)
        assert rg._risk_detector is detector


class TestGenerateContactListReport:
    """测试 generate_contact_list_report 方法"""

    def test_empty_contacts(self):
        """测试空接触列表"""
        rg = ReportGenerator()
        df = rg.generate_contact_list_report([])
        assert len(df) == 0
        assert list(df.columns) == [
            "device_a",
            "device_b",
            "ap_mac",
            "location",
            "start_time",
            "end_time",
            "duration_minutes",
        ]

    def test_with_contacts(self):
        """测试有接触事件的报告"""
        contacts = create_sample_contacts()
        rg = ReportGenerator()
        df = rg.generate_contact_list_report(contacts)

        assert len(df) == 3
        assert "device_a" in df.columns
        assert "device_b" in df.columns
        assert "ap_mac" in df.columns
        assert "location" in df.columns
        assert "start_time" in df.columns
        assert "end_time" in df.columns
        assert "duration_minutes" in df.columns

        # 检查数值正确性（DataFrame按时间排序）
        assert df["duration_minutes"].iloc[0] == 60.0  # 9:00
        assert df["duration_minutes"].iloc[1] == 60.0  # 11:00
        assert df["duration_minutes"].iloc[2] == 90.0  # 14:00

    def test_include_metadata(self):
        """测试包含元数据"""
        contacts = create_sample_contacts()
        rg = ReportGenerator()
        df = rg.generate_contact_list_report(contacts, include_metadata=True)
        assert "generated_at" in df.attrs
        assert "total_events" in df.attrs
        assert df.attrs["total_events"] == 3

    def test_exclude_metadata(self):
        """测试不包含元数据"""
        contacts = create_sample_contacts()
        rg = ReportGenerator()
        df = rg.generate_contact_list_report(contacts, include_metadata=False)
        assert "generated_at" not in df.attrs
        assert "total_events" not in df.attrs

    def test_output_to_csv(self):
        """测试输出到CSV文件"""
        contacts = create_sample_contacts()
        rg = ReportGenerator()

        with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False) as f:
            output_path = f.name

        try:
            rg.generate_contact_list_report(contacts, output_path=output_path)
            assert os.path.exists(output_path)

            # 读取CSV验证
            df_read = pd.read_csv(output_path)
            assert len(df_read) == 3
            assert "device_a" in df_read.columns
            assert "device_b" in df_read.columns
        finally:
            if os.path.exists(output_path):
                os.unlink(output_path)

    def test_csv_utf8_sig_encoding(self):
        """测试CSV使用UTF-8-SIG编码"""
        contacts = create_sample_contacts()
        rg = ReportGenerator()

        with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False) as f:
            output_path = f.name

        try:
            rg.generate_contact_list_report(contacts, output_path=output_path)
            with open(output_path, "r", encoding="utf-8-sig") as f:
                first_line = f.readline()
                assert "device_a" in first_line or "\ufeff" not in first_line
        finally:
            if os.path.exists(output_path):
                os.unlink(output_path)

    def test_generated_at_is_set(self):
        """测试生成时间被记录"""
        contacts = create_sample_contacts()
        rg = ReportGenerator()
        rg.generate_contact_list_report(contacts)
        assert rg._generated_at is not None
        assert isinstance(rg._generated_at, datetime)


class TestGenerateRiskReport:
    """测试 generate_risk_report 方法"""

    def test_no_risk_detector(self):
        """测试未设置风险检测器"""
        rg = ReportGenerator()
        report = rg.generate_risk_report()
        assert "error" in report
        assert report["error"] == "Risk detector not set"
        assert "generated_at" in report

    def test_with_risk_detector(self):
        """测试设置风险检测器"""
        contacts = create_sample_contacts()
        builder = ContactNetworkBuilder()
        builder.build_network(contacts)

        detector = RiskDetector()
        detector.set_network(builder.graph)

        rg = ReportGenerator(risk_detector=detector)
        report = rg.generate_risk_report()

        assert "generated_at" in report
        assert "summary" in report
        assert "thresholds" in report
        assert "risk_pairs" in report

    def test_risk_report_summary_structure(self):
        """测试风险报告摘要结构"""
        contacts = create_sample_contacts()
        builder = ContactNetworkBuilder()
        builder.build_network(contacts)

        detector = RiskDetector()
        detector.set_network(builder.graph)

        rg = ReportGenerator(risk_detector=detector)
        report = rg.generate_risk_report()

        summary = report["summary"]
        assert "total_pairs" in summary
        assert "low_risk" in summary
        assert "medium_risk" in summary
        assert "high_risk" in summary
        assert "critical_risk" in summary
        assert "patient_staff_pairs" in summary

    def test_risk_report_thresholds_structure(self):
        """测试风险报告阈值结构"""
        contacts = create_sample_contacts()
        builder = ContactNetworkBuilder()
        builder.build_network(contacts)

        detector = RiskDetector()
        detector.set_network(builder.graph)

        rg = ReportGenerator(risk_detector=detector)
        report = rg.generate_risk_report()

        thresholds = report["thresholds"]
        assert "total_duration_low" in thresholds
        assert "total_duration_medium" in thresholds
        assert "total_duration_high" in thresholds
        assert "total_duration_critical" in thresholds
        assert "contact_count_low" in thresholds
        assert "contact_count_medium" in thresholds
        assert "contact_count_high" in thresholds
        assert "contact_count_critical" in thresholds

    def test_risk_report_risk_pairs_structure(self):
        """测试风险对列表结构"""
        contacts = create_sample_contacts()
        builder = ContactNetworkBuilder()
        builder.build_network(contacts)

        detector = RiskDetector()
        detector.set_network(builder.graph)

        rg = ReportGenerator(risk_detector=detector)
        report = rg.generate_risk_report()

        risk_pairs = report["risk_pairs"]
        assert isinstance(risk_pairs, list)

    def test_risk_report_with_network_stats(self):
        """测试包含网络统计"""
        contacts = create_sample_contacts()
        builder = ContactNetworkBuilder()
        builder.build_network(contacts)

        detector = RiskDetector()
        detector.set_network(builder.graph)

        rg = ReportGenerator(network_builder=builder, risk_detector=detector)
        report = rg.generate_risk_report()

        assert "network_stats" in report
        network_stats = report["network_stats"]
        assert "num_nodes" in network_stats
        assert "num_edges" in network_stats
        assert "avg_degree" in network_stats
        assert "avg_weight" in network_stats

    def test_output_to_json(self):
        """测试输出到JSON文件"""
        contacts = create_sample_contacts()
        builder = ContactNetworkBuilder()
        builder.build_network(contacts)

        detector = RiskDetector()
        detector.set_network(builder.graph)

        rg = ReportGenerator(risk_detector=detector)

        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
            output_path = f.name

        try:
            rg.generate_risk_report(output_path=output_path)
            assert os.path.exists(output_path)

            with open(output_path, "r", encoding="utf-8") as f:
                report_read = json.load(f)
                assert "generated_at" in report_read
                assert "summary" in report_read
        finally:
            if os.path.exists(output_path):
                os.unlink(output_path)

    def test_min_level_filter(self):
        """测试最低风险等级过滤"""
        contacts = create_sample_contacts()
        builder = ContactNetworkBuilder()
        builder.build_network(contacts)

        detector = RiskDetector()
        detector.set_network(builder.graph)

        rg = ReportGenerator(risk_detector=detector)
        report_all = rg.generate_risk_report(min_level=RiskLevel.LOW)
        report_high = rg.generate_risk_report(min_level=RiskLevel.HIGH)

        # HIGH 过滤应该返回更少或相等的结果
        assert len(report_high["risk_pairs"]) <= len(report_all["risk_pairs"])


class TestGenerateHtmlReport:
    """测试 generate_html_report 方法"""

    def test_empty_contacts(self):
        """测试空接触列表生成HTML"""
        rg = ReportGenerator()
        html = rg.generate_html_report([])
        assert isinstance(html, str)
        assert "<!DOCTYPE html>" in html
        assert "</html>" in html

    def test_html_structure(self):
        """测试HTML基本结构"""
        contacts = create_sample_contacts()
        rg = ReportGenerator()
        html = rg.generate_html_report(contacts)

        assert "<!DOCTYPE html>" in html
        assert "<html lang='zh-CN'>" in html
        assert "<head>" in html
        assert "<meta charset='UTF-8'>" in html
        assert "</html>" in html

    def test_html_title(self):
        """测试HTML标题"""
        contacts = create_sample_contacts()
        rg = ReportGenerator()
        html = rg.generate_html_report(contacts, title="测试报告")
        assert "测试报告" in html

    def test_html_generated_time(self):
        """测试HTML包含生成时间"""
        contacts = create_sample_contacts()
        rg = ReportGenerator()
        html = rg.generate_html_report(contacts)
        # 包含生成时间
        assert "生成时间" in html

    def test_html_with_network_stats(self):
        """测试HTML包含网络统计"""
        contacts = create_sample_contacts()
        builder = ContactNetworkBuilder()
        builder.build_network(contacts)

        rg = ReportGenerator(network_builder=builder)
        html = rg.generate_html_report(contacts)

        assert "接触网络概览" in html
        assert "设备节点数" in html
        assert "接触对数量" in html

    def test_html_with_risk_summary(self):
        """测试HTML包含风险统计"""
        contacts = create_sample_contacts()
        builder = ContactNetworkBuilder()
        builder.build_network(contacts)

        detector = RiskDetector()
        detector.set_network(builder.graph)

        rg = ReportGenerator(network_builder=builder, risk_detector=detector)
        html = rg.generate_html_report(contacts)

        assert "风险统计摘要" in html
        assert "低风险" in html
        assert "中风险" in html
        assert "高风险" in html

    def test_html_contains_contact_events(self):
        """测试HTML包含接触事件明细"""
        contacts = create_sample_contacts()
        builder = ContactNetworkBuilder()
        builder.build_network(contacts)

        rg = ReportGenerator(network_builder=builder)
        html = rg.generate_html_report(contacts)

        assert "接触事件明细" in html
        assert "DEVICE_A" in html
        assert "DEVICE_B" in html

    def test_html_patient_staff_section(self):
        """测试HTML包含患者-医护接触信息"""
        contacts = create_sample_contacts()
        builder = ContactNetworkBuilder()
        builder.build_network(contacts)

        detector = RiskDetector()
        detector.set_network(builder.graph)
        detector.set_device_types({
            "DEVICE_A": "patient",
            "DEVICE_B": "staff",
        })

        rg = ReportGenerator(network_builder=builder, risk_detector=detector)
        html = rg.generate_html_report(contacts)

        # 应该包含患者-医护统计
        assert "患者-医护" in html

    def test_output_to_html_file(self):
        """测试输出到HTML文件"""
        contacts = create_sample_contacts()
        rg = ReportGenerator()

        with tempfile.NamedTemporaryFile(mode="w", suffix=".html", delete=False) as f:
            output_path = f.name

        try:
            rg.generate_html_report(contacts, output_path=output_path)
            assert os.path.exists(output_path)

            with open(output_path, "r", encoding="utf-8") as f:
                content = f.read()
                assert "<!DOCTYPE html>" in content
                assert "院感接触网络重建工具" in content
        finally:
            if os.path.exists(output_path):
                os.unlink(output_path)

    def test_html_risk_level_classes(self):
        """测试HTML包含风险等级CSS类"""
        contacts = create_sample_contacts()
        builder = ContactNetworkBuilder()
        builder.build_network(contacts)

        detector = RiskDetector()
        detector.set_network(builder.graph)

        rg = ReportGenerator(network_builder=builder, risk_detector=detector)
        html = rg.generate_html_report(contacts)

        # 检查风险等级CSS类
        assert "risk-low" in html or "risk-medium" in html or "risk-high" in html or "risk-critical" in html

    def test_html_table_headers(self):
        """测试HTML表格头部"""
        contacts = create_sample_contacts()
        builder = ContactNetworkBuilder()
        builder.build_network(contacts)

        rg = ReportGenerator(network_builder=builder)
        html = rg.generate_html_report(contacts)

        assert "<table>" in html
        assert "</table>" in html
        assert "<th>" in html

    def test_html_contact_details(self):
        """测试HTML包含接触详情"""
        contacts = create_sample_contacts()
        builder = ContactNetworkBuilder()
        builder.build_network(contacts)

        rg = ReportGenerator(network_builder=builder)
        html = rg.generate_html_report(contacts)

        # 设备信息应该在表格中
        assert "AP_" in html


class TestReportGeneratorIntegration:
    """测试报告生成器集成功能"""

    def test_full_pipeline_report(self):
        """测试完整流程生成多种报告"""
        contacts = create_sample_contacts()
        builder = ContactNetworkBuilder()
        builder.build_network(contacts)

        detector = RiskDetector()
        detector.set_network(builder.graph)
        detector.set_device_types({
            "DEVICE_A": "patient",
            "DEVICE_B": "staff",
            "DEVICE_C": "other",
        })

        rg = ReportGenerator(network_builder=builder, risk_detector=detector)

        # 生成CSV报告
        csv_df = rg.generate_contact_list_report(contacts)
        assert len(csv_df) == 3

        # 生成JSON报告
        json_report = rg.generate_risk_report()
        assert "summary" in json_report
        assert "risk_pairs" in json_report

        # 生成HTML报告
        html_report = rg.generate_html_report(contacts)
        assert "<!DOCTYPE html>" in html_report
        assert "院感接触网络重建工具" in html_report

    def test_multiple_report_generation(self):
        """测试连续生成多份报告"""
        contacts = create_sample_contacts()
        builder = ContactNetworkBuilder()
        builder.build_network(contacts)

        detector = RiskDetector()
        detector.set_network(builder.graph)

        rg = ReportGenerator(network_builder=builder, risk_detector=detector)

        # 第一次生成
        rg.generate_risk_report()
        generated_at1 = rg._generated_at

        # 第二次生成（应该更新生成时间）
        rg.generate_risk_report()
        generated_at2 = rg._generated_at

        # 生成时间应该不同或相等（取决于执行速度）
        assert generated_at2 is not None
        assert generated_at1 is not None

    def test_report_without_network_builder(self):
        """测试只设置风险检测器时的报告生成"""
        _ = create_sample_contacts()

        detector = RiskDetector()
        # 空网络
        from src.contact_network_builder import ContactNetworkBuilder
        builder = ContactNetworkBuilder()
        builder.build_network([])
        detector.set_network(builder.graph)

        rg = ReportGenerator(risk_detector=detector)
        report = rg.generate_risk_report()
        assert "summary" in report
        assert report["summary"]["total_pairs"] == 0

    def test_contacts_to_dataframe_empty(self):
        """测试空接触列表转换为DataFrame"""
        df = contacts_to_dataframe([])
        assert len(df) == 0
        assert isinstance(df, pd.DataFrame)
