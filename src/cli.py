"""
CLI - 命令行批量查询工具

提供以下子命令：
- analyze: 分析AP日志，生成接触网络和高风险报告
- query-device: 查询单设备接触网络
- query-pair: 查询两设备接触关系
- export-report: 导出报告（CSV/JSON/HTML）
"""

import argparse
import json
import sys
from pathlib import Path

from .ap_log_parser import APLogParser
from .contact_engine import detect_contacts
from .contact_network_builder import ContactNetworkBuilder
from .report_generator import ReportGenerator
from .risk_detector import RiskDetector, RiskLevel


def cmd_analyze(args) -> int:
    """分析AP日志子命令"""
    input_path = Path(args.input)
    if not input_path.exists():
        print(f"错误：输入文件不存在: {input_path}", file=sys.stderr)
        return 1

    threshold = args.threshold
    output_dir = Path(args.output) if args.output else Path("output")
    output_dir.mkdir(parents=True, exist_ok=True)

    # 解析日志
    parser = APLogParser()
    if input_path.suffix.lower() == ".csv":
        df = parser.parse_csv(str(input_path))
    elif input_path.suffix.lower() == ".json":
        df = parser.parse_json(str(input_path))
    else:
        print(f"错误：不支持的文件格式: {input_path.suffix}", file=sys.stderr)
        return 1

    print(f"[分析] 已加载 {len(df)} 条AP日志记录")

    # 检测接触事件
    events = detect_contacts(df, threshold_minutes=threshold)
    print(f"[分析] 检测到 {len(events)} 个接触事件")

    # 构建网络
    builder = ContactNetworkBuilder()
    builder.build_network(events)
    stats = builder.get_network_stats()
    print(f"[分析] 接触网络：{stats.num_nodes} 节点, {stats.num_edges} 边")

    # 风险检测
    detector = RiskDetector()
    detector.set_network(builder.graph)
    risk_pairs = detector.detect_high_risk_pairs(min_level=RiskLevel[args.min_risk.upper()])
    print(f"[分析] 高风险接触对：{len(risk_pairs)} 对")

    # 生成报告
    report_gen = ReportGenerator(network_builder=builder, risk_detector=detector)

    # CSV 接触清单
    csv_path = output_dir / "contacts.csv"
    report_gen.generate_contact_list_report(events, str(csv_path))
    print(f"[导出] 接触清单已保存: {csv_path}")

    # JSON 风险报告
    json_path = output_dir / "risk_report.json"
    report_gen.generate_risk_report(min_level=RiskLevel[args.min_risk.upper()], output_path=str(json_path))
    print(f"[导出] 风险报告已保存: {json_path}")

    # HTML 报告
    if args.html:
        html_path = output_dir / "report.html"
        report_gen.generate_html_report(events, str(html_path))
        print(f"[导出] HTML报告已保存: {html_path}")

    # 终端摘要
    summary = detector.get_risk_summary()
    print("\n=== 风险统计摘要 ===")
    print(f"  低风险：{summary['low_risk']}")
    print(f"  中风险：{summary['medium_risk']}")
    print(f"  高风险：{summary['high_risk']}")
    print(f"  极高风险：{summary['critical_risk']}")
    print(f"  患者-医护接触：{summary['patient_staff_pairs']} 对")

    return 0


def cmd_query_device(args) -> int:
    """查询单设备接触网络子命令"""
    device_id = args.device
    input_path = Path(args.input)
    threshold = args.threshold

    if not input_path.exists():
        print(f"错误：输入文件不存在: {input_path}", file=sys.stderr)
        return 1

    # 解析日志
    parser = APLogParser()
    if input_path.suffix.lower() == ".csv":
        df = parser.parse_csv(str(input_path))
    elif input_path.suffix.lower() == ".json":
        df = parser.parse_json(str(input_path))
    else:
        print(f"错误：不支持的文件格式: {input_path.suffix}", file=sys.stderr)
        return 1

    # 检测接触并构建网络
    events = detect_contacts(df, threshold_minutes=threshold)
    builder = ContactNetworkBuilder()
    builder.build_network(events)

    # 查询设备
    neighbors = builder.get_neighbors(device_id, min_duration=args.min_duration)

    if args.format == "json":
        output = {
            "device": device_id,
            "threshold_minutes": threshold,
            "total_contacts": len(neighbors),
            "neighbors": neighbors,
        }
        print(json.dumps(output, ensure_ascii=False, indent=2))
    else:
        print(f"\n=== 设备 {device_id} 的接触网络 ===")
        if not neighbors:
            print("  无接触记录")
        else:
            for n in neighbors:
                locs = ", ".join(n["locations"][:2])
                print(f"  {n['neighbor']}: {n['total_duration']:.1f}分钟, {n['contact_count']}次, 地点: {locs}")

    return 0


def cmd_query_pair(args) -> int:
    """查询两设备接触关系子命令"""
    device_a = args.device_a
    device_b = args.device_b
    input_path = Path(args.input)
    threshold = args.threshold

    if not input_path.exists():
        print(f"错误：输入文件不存在: {input_path}", file=sys.stderr)
        return 1

    # 解析日志
    parser = APLogParser()
    if input_path.suffix.lower() == ".csv":
        df = parser.parse_csv(str(input_path))
    elif input_path.suffix.lower() == ".json":
        df = parser.parse_json(str(input_path))
    else:
        print(f"错误：不支持的文件格式: {input_path.suffix}", file=sys.stderr)
        return 1

    # 检测指定两设备的接触
    from .contact_engine import detect_contacts_between
    events = detect_contacts_between(df, device_a, device_b, threshold_minutes=threshold)

    if args.format == "json":
        output = {
            "device_a": device_a,
            "device_b": device_b,
            "threshold_minutes": threshold,
            "total_events": len(events),
            "total_duration_minutes": sum(e.duration_minutes for e in events),
            "events": [e.to_dict() for e in events],
        }
        print(json.dumps(output, ensure_ascii=False, indent=2))
    else:
        print(f"\n=== 设备 {device_a} 与 {device_b} 的接触关系 ===")
        if not events:
            print("  无接触记录（未满足时间阈值）")
        else:
            total = sum(e.duration_minutes for e in events)
            print(f"  接触次数：{len(events)}")
            print(f"  累计时长：{total:.1f} 分钟")
            for e in events:
                print(f"  - {e.start_time} ~ {e.end_time} @ {e.location}, {e.duration_minutes:.1f}分钟")

    return 0


def cmd_export_report(args) -> int:
    """导出报告子命令"""
    input_path = Path(args.input)
    output_path = Path(args.output)
    threshold = args.threshold
    fmt = args.format

    if not input_path.exists():
        print(f"错误：输入文件不存在: {input_path}", file=sys.stderr)
        return 1

    # 解析日志
    parser = APLogParser()
    if input_path.suffix.lower() == ".csv":
        df = parser.parse_csv(str(input_path))
    elif input_path.suffix.lower() == ".json":
        df = parser.parse_json(str(input_path))
    else:
        print(f"错误：不支持的文件格式: {input_path.suffix}", file=sys.stderr)
        return 1

    # 检测接触并构建网络
    events = detect_contacts(df, threshold_minutes=threshold)
    builder = ContactNetworkBuilder()
    builder.build_network(events)

    detector = RiskDetector()
    detector.set_network(builder.graph)

    report_gen = ReportGenerator(network_builder=builder, risk_detector=detector)

    if fmt == "csv":
        report_gen.generate_contact_list_report(events, str(output_path))
        print(f"CSV报告已导出: {output_path}")
    elif fmt == "json":
        report_gen.generate_risk_report(output_path=str(output_path))
        print(f"JSON报告已导出: {output_path}")
    elif fmt == "html":
        report_gen.generate_html_report(events, str(output_path))
        print(f"HTML报告已导出: {output_path}")
    else:
        print(f"错误：不支持的格式: {fmt}", file=sys.stderr)
        return 1

    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="infection-contact-network-inferrer",
        description="院感接触网络重建工具 - 基于Wi-Fi AP日志的时空共现分析",
    )
    subparsers = parser.add_subparsers(dest="command", help="子命令")

    # analyze 子命令
    p_analyze = subparsers.add_parser("analyze", help="分析AP日志，生成接触网络和风险报告")
    p_analyze.add_argument("--input", "-i", required=True, help="输入AP日志文件路径（CSV或JSON）")
    p_analyze.add_argument("--output", "-o", help="输出目录路径（默认: output/）")
    p_analyze.add_argument("--threshold", "-t", type=float, default=30.0, help="接触时间阈值（分钟，默认30）")
    p_analyze.add_argument("--min-risk", default="LOW", choices=["LOW", "MEDIUM", "HIGH", "CRITICAL"], help="最低风险等级")
    p_analyze.add_argument("--html", action="store_true", help="同时生成HTML报告")
    p_analyze.set_defaults(func=cmd_analyze)

    # query-device 子命令
    p_device = subparsers.add_parser("query-device", help="查询单设备的接触网络")
    p_device.add_argument("--input", "-i", required=True, help="输入AP日志文件路径")
    p_device.add_argument("--device", "-d", required=True, help="设备MAC地址或ID")
    p_device.add_argument("--threshold", "-t", type=float, default=30.0, help="接触时间阈值（分钟）")
    p_device.add_argument("--min-duration", type=float, default=0.0, help="最小累计接触时长过滤（分钟）")
    p_device.add_argument("--format", "-f", default="text", choices=["text", "json"], help="输出格式")
    p_device.set_defaults(func=cmd_query_device)

    # query-pair 子命令
    p_pair = subparsers.add_parser("query-pair", help="查询两设备之间的接触关系")
    p_pair.add_argument("--input", "-i", required=True, help="输入AP日志文件路径")
    p_pair.add_argument("--device-a", required=True, help="设备A的MAC地址或ID")
    p_pair.add_argument("--device-b", required=True, help="设备B的MAC地址或ID")
    p_pair.add_argument("--threshold", "-t", type=float, default=30.0, help="接触时间阈值（分钟）")
    p_pair.add_argument("--format", "-f", default="text", choices=["text", "json"], help="输出格式")
    p_pair.set_defaults(func=cmd_query_pair)

    # export-report 子命令
    p_export = subparsers.add_parser("export-report", help="导出分析报告")
    p_export.add_argument("--input", "-i", required=True, help="输入AP日志文件路径")
    p_export.add_argument("--output", "-o", required=True, help="输出文件路径")
    p_export.add_argument("--threshold", "-t", type=float, default=30.0, help="接触时间阈值（分钟）")
    p_export.add_argument("--format", "-f", required=True, choices=["csv", "json", "html"], help="报告格式")
    p_export.set_defaults(func=cmd_export_report)

    args = parser.parse_args(argv)

    if args.command is None:
        parser.print_help()
        return 0

    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
