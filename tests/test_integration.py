"""
Integration tests for end-to-end analysis pipeline.

Tests the complete flow: Mock Data Generation → Parsing → Contact Detection
→ Network Building → Risk Detection → Report Generation.
"""

import os
import tempfile

from src.ap_log_parser import APLogParser
from src.contact_engine import detect_contacts
from src.contact_network_builder import ContactNetworkBuilder
from src.mock_ap_log_generator import generate_ap_log
from src.report_generator import ReportGenerator
from src.risk_detector import RiskDetector


class TestEndToEndAnalysisPipeline:
    """端到端分析流程集成测试"""

    def test_full_pipeline_small_dataset(self):
        """测试完整流程：小规模数据集（10设备、3AP、2小时、重叠率0.5）"""
        # Step 1: 生成 Mock 数据
        n_devices = 10
        n_aps = 3
        time_range_hours = 2
        overlap_rate = 0.5

        df = generate_ap_log(
            n_devices=n_devices,
            n_aps=n_aps,
            time_range_hours=time_range_hours,
            overlap_rate=overlap_rate,
            seed=42,
        )

        # 验证：数据非空
        assert len(df) > 0, "生成的AP日志不应为空"
        assert "device_mac" in df.columns, "缺少 device_mac 列"
        assert "ap_mac" in df.columns, "缺少 ap_mac 列"
        assert "associate_time" in df.columns, "缺少 associate_time 列"
        assert "disassociate_time" in df.columns, "缺少 disassociate_time 列"

        # Step 2: 解析数据（使用 DataFrame 直接解析）
        parser = APLogParser()
        normalized_df = parser.parse_dataframe(df)

        # 验证：标准化输出
        assert len(normalized_df) > 0, "解析后数据不应为空"
        assert "device_mac" in normalized_df.columns
        assert "ap_mac" in normalized_df.columns

        # Step 3: 检测接触事件
        threshold_minutes = 30
        contacts = detect_contacts(normalized_df, threshold_minutes=threshold_minutes)

        # 验证：接触事件数量合理（设备多、AP多，应有接触事件）
        assert isinstance(contacts, list), "接触事件应为列表"

        # Step 4: 构建接触网络
        builder = ContactNetworkBuilder()
        graph = builder.build_network(contacts)

        # 验证：图结构正确
        assert graph is not None, "网络图不应为空"
        assert graph.number_of_nodes() > 0, "网络节点数应大于0"
        assert graph.number_of_nodes() <= n_devices, "节点数不应超过设备数"
        if len(contacts) > 0:
            assert graph.number_of_edges() > 0, "有接触事件时应存在边"

        # Step 5: 获取网络统计
        stats = builder.get_network_stats()

        # 验证：统计值在合理范围
        assert stats.num_nodes > 0, "节点数应大于0"
        assert stats.num_nodes <= n_devices, f"节点数({stats.num_nodes})不应超过设备数({n_devices})"
        assert stats.num_edges >= 0, "边数应>=0"
        assert stats.avg_degree >= 0, "平均度数应>=0"
        assert stats.avg_weight >= 0, "平均权重应>=0"
        assert stats.density >= 0, "密度应>=0"
        assert stats.density <= 1, "密度应<=1"
        if stats.num_edges > 0:
            assert stats.avg_degree > 0, "有边时平均度数应>0"
            assert stats.avg_weight > 0, "有边时平均权重应>0"

        # Step 6: 风险检测
        device_types = {}
        for device in graph.nodes():
            if "patient" in str(device).lower() or "P" in str(device):
                device_types[device] = "patient"
            elif "staff" in str(device).lower() or "S" in str(device):
                device_types[device] = "staff"
            else:
                device_types[device] = "unknown"

        detector = RiskDetector()
        detector.set_network(graph)
        detector.set_device_types(device_types)
        high_risk_pairs = detector.detect_high_risk_pairs()

        # 验证：高风险对列表存在（可能为空）
        assert isinstance(high_risk_pairs, list), "高风险对列表应为列表"

        # Step 7: 报告生成
        rg = ReportGenerator()
        rg.set_network_builder(builder)
        rg.set_risk_detector(detector)

        csv_df = rg.generate_contact_list_report(contacts)
        assert csv_df is not None, "CSV报告不应为空"
        assert len(csv_df) > 0, "CSV报告内容不应为空"

        risk_report = rg.generate_risk_report()
        assert risk_report is not None, "风险报告不应为空"
        assert isinstance(risk_report, dict), "风险报告应为字典"

        # 验证 CSV DataFrame 格式
        assert "device_a" in csv_df.columns or "device" in str(csv_df.columns).lower(), "CSV应有设备相关列"

    def test_full_pipeline_medium_dataset(self):
        """测试完整流程：中等规模数据集（30设备、5AP、6小时、重叠率0.4）"""
        # Step 1: 生成 Mock 数据
        df = generate_ap_log(
            n_devices=30,
            n_aps=5,
            time_range_hours=6,
            overlap_rate=0.4,
            seed=123,
        )

        assert len(df) > 0

        # Step 2: 解析
        parser = APLogParser()
        normalized_df = parser.parse_dataframe(df)

        # Step 3: 检测接触
        contacts = detect_contacts(normalized_df, threshold_minutes=30)

        # Step 4: 构建网络
        builder = ContactNetworkBuilder()
        graph = builder.build_network(contacts)

        # Step 5: 统计
        stats = builder.get_network_stats()

        # 验证：中等规模数据集统计合理性
        assert stats.num_nodes <= 30, "节点数不应超过设备总数"
        if stats.num_edges > 0:
            assert stats.max_degree <= stats.num_nodes - 1, "最大度数不应超过节点数-1"
            expected_density = (2 * stats.num_edges) / (stats.num_nodes * (stats.num_nodes - 1)) if stats.num_nodes > 1 else 0
            assert abs(stats.density - expected_density) < 0.01, "密度计算应正确"

        # Step 6: 风险检测
        device_types = {}
        for device in graph.nodes():
            if hash(device) % 3 == 0:
                device_types[device] = "patient"
            elif hash(device) % 3 == 1:
                device_types[device] = "staff"
            else:
                device_types[device] = "unknown"

        detector = RiskDetector()
        detector.set_network(graph)
        detector.set_device_types(device_types)
        # 运行风险检测（结果供后续报告使用）
        detector.detect_high_risk_pairs()

        # Step 7: 报告生成
        rg = ReportGenerator()
        rg.set_network_builder(builder)
        rg.set_risk_detector(detector)

        html_report = rg.generate_html_report(contacts)
        assert html_report is not None, "HTML报告不应为空"
        assert len(html_report) > 0, "HTML报告内容不应为空"
        assert "<html" in html_report.lower(), "应为有效的HTML内容"

        risk_summary = detector.get_risk_summary()
        assert "total_pairs" in risk_summary, "风险摘要应包含总数"

    def test_full_pipeline_with_csv_file(self):
        """测试完整流程：从CSV文件读取数据"""
        # Step 1: 生成 Mock 数据并保存到临时文件
        df = generate_ap_log(
            n_devices=20,
            n_aps=4,
            time_range_hours=4,
            overlap_rate=0.5,
            seed=999,
        )

        with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False, newline="") as f:
            df.to_csv(f.name, index=False)
            csv_path = f.name

        try:
            # Step 2: 从文件解析
            parser = APLogParser()
            normalized_df = parser.parse_csv(csv_path)

            assert len(normalized_df) == len(df), "解析后记录数应一致"

            # Step 3-7: 继续完整流程
            contacts = detect_contacts(normalized_df, threshold_minutes=30)
            builder = ContactNetworkBuilder()
            builder.build_network(contacts)
            stats = builder.get_network_stats()

            assert stats.num_nodes > 0, "节点数应大于0"

            # 导出边列表
            edge_list = builder.export_edge_list()
            assert len(edge_list) > 0, "边列表应非空"

        finally:
            os.unlink(csv_path)

    def test_full_pipeline_no_contacts(self):
        """测试完整流程：无接触场景（设置极高阈值确保无接触被检测）"""
        # 生成中等规模数据，但使用极高阈值确保无接触事件被检测到
        df = generate_ap_log(
            n_devices=20,
            n_aps=3,
            time_range_hours=4,
            overlap_rate=0.5,
            seed=1,
        )

        parser = APLogParser()
        normalized_df = parser.parse_dataframe(df)

        # 使用极高阈值（9999分钟），确保没有接触事件被检测到
        contacts = detect_contacts(normalized_df, threshold_minutes=9999)

        builder = ContactNetworkBuilder()
        builder.build_network(contacts)

        stats = builder.get_network_stats()
        assert stats.num_nodes == 0, "无接触时节点数应为0"
        assert stats.num_edges == 0, "无接触时边数应为0"

        # 无接触时报告生成也应正常
        rg = ReportGenerator()
        rg.set_network_builder(builder)
        csv_report = rg.generate_contact_list_report(contacts)
        assert csv_report is not None

    def test_full_pipeline_json_report_structure(self):
        """测试完整流程：JSON报告结构完整性"""
        df = generate_ap_log(
            n_devices=15,
            n_aps=3,
            time_range_hours=3,
            overlap_rate=0.5,
            seed=777,
        )

        parser = APLogParser()
        normalized_df = parser.parse_dataframe(df)
        contacts = detect_contacts(normalized_df, threshold_minutes=30)
        builder = ContactNetworkBuilder()
        graph = builder.build_network(contacts)

        device_types = {device: "patient" if i % 2 == 0 else "staff" for i, device in enumerate(graph.nodes())}
        detector = RiskDetector()
        detector.set_network(graph)
        detector.set_device_types(device_types)
        detector.detect_high_risk_pairs()

        rg = ReportGenerator()
        rg.set_network_builder(builder)
        rg.set_risk_detector(detector)
        risk_report = rg.generate_risk_report()

        # generate_risk_report returns a dict directly
        assert isinstance(risk_report, dict), "风险报告应为字典"

        # 验证报告结构
        assert "generated_at" in risk_report, "报告应包含生成时间"
        assert "thresholds" in risk_report, "报告应包含阈值配置"
        assert "risk_pairs" in risk_report, "报告应包含风险对列表"

        # network_stats 可能存在（如果设置了 network_builder）
        if "network_stats" in risk_report:
            ns = risk_report["network_stats"]
            assert "num_nodes" in ns
            assert "num_edges" in ns
            assert "avg_degree" in ns
            assert "avg_weight" in ns

    def test_full_pipeline_network_stats_reasonable(self):
        """测试完整流程：网络统计算法正确性验证"""
        # 使用已知数据验证统计
        df = generate_ap_log(
            n_devices=8,
            n_aps=2,
            time_range_hours=2,
            overlap_rate=0.8,  # 高重叠率确保有足够接触
            seed=2024,
        )

        parser = APLogParser()
        normalized_df = parser.parse_dataframe(df)
        contacts = detect_contacts(normalized_df, threshold_minutes=20)
        builder = ContactNetworkBuilder()
        graph = builder.build_network(contacts)

        stats = builder.get_network_stats()

        # 验证：度数上界
        assert stats.max_degree <= stats.num_nodes - 1

        # 验证：平均权重 = 总权重 / 边数
        if stats.num_edges > 0:
            total_weight = sum(graph[u][v]["weight"] for u, v in graph.edges())
            assert abs(stats.avg_weight - total_weight / stats.num_edges) < 0.01

        # 验证：边数上界（完全图边数）
        max_possible_edges = stats.num_nodes * (stats.num_nodes - 1) // 2
        assert stats.num_edges <= max_possible_edges

    def test_full_pipeline_patient_staff_contact_tracking(self):
        """测试完整流程：患者-医护接触追踪"""
        df = generate_ap_log(
            n_devices=20,
            n_aps=3,
            time_range_hours=4,
            overlap_rate=0.5,
            seed=333,
        )

        parser = APLogParser()
        normalized_df = parser.parse_dataframe(df)
        contacts = detect_contacts(normalized_df, threshold_minutes=30)
        builder = ContactNetworkBuilder()
        graph = builder.build_network(contacts)

        # 设置设备类型
        device_types = {}
        for device in graph.nodes():
            device_types[device] = "patient" if "patient" in str(device).lower() or "P" in str(device) else "staff"

        detector = RiskDetector()
        detector.set_network(graph)
        detector.set_device_types(device_types)
        detector.detect_high_risk_pairs()

        # 获取患者-医护接触
        patient_staff_contacts = detector.get_patient_staff_contacts()

        assert isinstance(patient_staff_contacts, list)

    def test_full_pipeline_html_report_contains_key_sections(self):
        """测试完整流程：HTML报告包含关键区块"""
        df = generate_ap_log(
            n_devices=12,
            n_aps=3,
            time_range_hours=3,
            overlap_rate=0.5,
            seed=555,
        )

        parser = APLogParser()
        normalized_df = parser.parse_dataframe(df)
        contacts = detect_contacts(normalized_df, threshold_minutes=30)
        builder = ContactNetworkBuilder()
        graph = builder.build_network(contacts)

        device_types = {device: ("patient" if i % 2 == 0 else "staff") for i, device in enumerate(graph.nodes())}
        detector = RiskDetector()
        detector.set_network(graph)
        detector.set_device_types(device_types)
        detector.detect_high_risk_pairs()

        rg = ReportGenerator()
        rg.set_network_builder(builder)
        rg.set_risk_detector(detector)
        html_report = rg.generate_html_report(contacts)

        # 验证HTML报告包含关键内容
        assert "<html" in html_report.lower()
        assert "network" in html_report.lower() or "接触" in html_report
        # HTML应包含表格结构
        assert "<table" in html_report.lower() or "<div" in html_report.lower()


class TestEndToEndWithDifferentThresholds:
    """不同阈值配置下的端到端测试"""

    def test_threshold_60_minutes(self):
        """测试60分钟阈值（更严格，只有长接触才被检测）"""
        df = generate_ap_log(
            n_devices=15,
            n_aps=3,
            time_range_hours=4,
            overlap_rate=0.5,
            seed=100,
        )

        parser = APLogParser()
        normalized_df = parser.parse_dataframe(df)
        contacts = detect_contacts(normalized_df, threshold_minutes=60)

        builder = ContactNetworkBuilder()
        builder.build_network(contacts)

        stats = builder.get_network_stats()

        # 严格阈值下，边数应较少
        assert stats.num_edges >= 0

        # 每个接触事件时长应>=60分钟
        for contact in contacts:
            assert contact.duration_minutes >= 60

    def test_threshold_10_minutes(self):
        """测试10分钟阈值（更宽松，更多接触被检测）"""
        df = generate_ap_log(
            n_devices=15,
            n_aps=3,
            time_range_hours=4,
            overlap_rate=0.5,
            seed=100,
        )

        parser = APLogParser()
        normalized_df = parser.parse_dataframe(df)
        contacts_strict = detect_contacts(normalized_df, threshold_minutes=60)
        contacts_loose = detect_contacts(normalized_df, threshold_minutes=10)

        # 宽松阈值应产生更多接触事件
        assert len(contacts_loose) >= len(contacts_strict)

        builder = ContactNetworkBuilder()
        builder.build_network(contacts_loose)
        stats = builder.get_network_stats()

        assert stats.num_nodes > 0
