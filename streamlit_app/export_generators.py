"""
Export Report Generators - 报告生成器

包含 CSV、JSON、HTML 报告生成函数。
"""

from datetime import datetime
from typing import TYPE_CHECKING, Any

import pandas as pd

if TYPE_CHECKING:
    from src.report_generator import ReportGenerator
    from src.contact_network_builder import ContactNetworkBuilder
    from src.risk_detector import RiskDetector


def generate_csv_report(
    report_gen: "ReportGenerator",
    contacts: Any = None,
) -> str:
    """生成接触清单 CSV 报告

    Args:
        report_gen: ReportGenerator 实例
        contacts: 接触事件列表或 DataFrame

    Returns:
        CSV 字符串
    """
    if contacts is not None:
        if isinstance(contacts, pd.DataFrame):
            return contacts.to_csv(index=False).encode("utf-8-sig")
        else:
            df = report_gen.contacts_to_dataframe(contacts)
            return df.to_csv(index=False).encode("utf-8-sig")
    return b""


def generate_json_report(
    report_gen: "ReportGenerator",
    network_builder: "ContactNetworkBuilder" = None,
    risk_detector: "RiskDetector" = None,
    contact_events: list = None,
) -> str:
    """生成风险报告 JSON

    Args:
        report_gen: ReportGenerator 实例
        network_builder: ContactNetworkBuilder 实例
        risk_detector: RiskDetector 实例
        contact_events: 接触事件列表

    Returns:
        JSON 字符串
    """
    report_data = {}

    # 网络统计
    if network_builder is not None:
        stats = network_builder.get_network_stats()
        report_data["network_stats"] = stats

    # 风险数据
    if risk_detector is not None:
        summary = risk_detector.get_risk_summary()
        report_data["risk_summary"] = summary

        all_pairs = risk_detector.detect_high_risk_pairs(include_non_risk=True)
        report_data["risk_pairs"] = [
            {
                "device_a": p.device_a,
                "device_b": p.device_b,
                "risk_level": p.risk_level.value,
                "risk_score": p.risk_score,
                "total_duration_minutes": p.total_duration_minutes,
                "contact_count": p.contact_count,
                "max_single_duration_minutes": p.max_single_duration_minutes,
                "is_patient_staff": p.is_patient_staff,
                "locations": p.locations,
            }
            for p in all_pairs
        ]

    # 接触事件
    if contact_events is not None:
        report_data["contact_events"] = [
            {
                "device_a": e.device_a,
                "device_b": e.device_b,
                "ap_mac": e.ap_mac,
                "location": e.location,
                "start_time": e.start_time.isoformat() if e.start_time else None,
                "end_time": e.end_time.isoformat() if e.end_time else None,
                "duration_minutes": e.duration_minutes,
            }
            for e in contact_events
        ]

    report_data["generated_at"] = datetime.now().isoformat()

    import json
    return json.dumps(report_data, ensure_ascii=False, indent=2).encode("utf-8")


def generate_html_report(
    report_gen: "ReportGenerator",
    network_builder: "ContactNetworkBuilder" = None,
    risk_detector: "RiskDetector" = None,
    contact_events: list = None,
) -> str:
    """生成完整 HTML 报告

    Args:
        report_gen: ReportGenerator 实例
        network_builder: ContactNetworkBuilder 实例
        risk_detector: RiskDetector 实例
        contact_events: 接触事件列表

    Returns:
        HTML 字符串
    """
    from src.risk_detector import RiskLevel

    # 获取统计数据
    network_stats = {}
    if network_builder is not None:
        network_stats = network_builder.get_network_stats()

    risk_summary = {}
    risk_pairs = []
    if risk_detector is not None:
        risk_summary = risk_detector.get_risk_summary()
        all_pairs = risk_detector.detect_high_risk_pairs(include_non_risk=True)
        risk_pairs = all_pairs

    # 生成HTML
    html_parts = [
        "<!DOCTYPE html>",
        "<html lang='zh-CN'>",
        "<head>",
        "<meta charset='UTF-8'>",
        "<meta name='viewport' content='width=device-width, initial-scale=1.0'>",
        "<title>院感接触网络分析报告</title>",
        "<style>",
        "body { font-family: 'Microsoft YaHei', Arial, sans-serif; margin: 40px; background: #f5f5f5; }",
        ".container { max-width: 1200px; margin: 0 auto; background: white; padding: 30px; border-radius: 8px; }",
        "h1 { color: #333; border-bottom: 3px solid #1890ff; padding-bottom: 15px; }",
        "h2 { color: #1890ff; margin-top: 30px; }",
        ".stat-cards { display: flex; flex-wrap: wrap; gap: 20px; margin: 20px 0; }",
        ".stat-card { flex: 1; min-width: 150px; background: #f8f9fa; padding: 20px; border-radius: 8px; text-align: center; }",
        ".stat-value { font-size: 32px; font-weight: bold; color: #1890ff; }",
        ".stat-label { font-size: 14px; color: #666; margin-top: 5px; }",
        "table { width: 100%; border-collapse: collapse; margin: 20px 0; }",
        "th { background: #1890ff; color: white; padding: 12px 8px; text-align: left; }",
        "td { padding: 10px 8px; border-bottom: 1px solid #eee; }",
        "tr:hover { background: #f5f5f5; }",
        ".badge { display: inline-block; padding: 2px 8px; border-radius: 4px; font-size: 12px; }",
        ".badge-low { background: #e6f7ff; color: #1890ff; }",
        ".badge-medium { background: #fff7e6; color: #fa8c16; }",
        ".badge-high { background: #fff1f0; color: #f5222d; }",
        ".badge-critical { background: #722ed1; color: white; }",
        ".footer { margin-top: 40px; padding-top: 20px; border-top: 1px solid #eee; color: #999; text-align: center; }",
        "</style>",
        "</head>",
        "<body>",
        "<div class='container'>",
        "<h1>🏥 院感接触网络分析报告</h1>",
        f"<p><strong>生成时间：</strong>{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>",
    ]

    # 网络统计卡片
    if network_stats:
        html_parts.extend([
            "<h2>📊 网络统计概览</h2>",
            "<div class='stat-cards'>",
            f"<div class='stat-card'><div class='stat-value'>{network_stats.get('nodes', 0)}</div><div class='stat-label'>设备数</div></div>",
            f"<div class='stat-card'><div class='stat-value'>{network_stats.get('edges', 0)}</div><div class='stat-label'>接触对数</div></div>",
            f"<div class='stat-card'><div class='stat-value'>{network_stats.get('avg_degree', 0):.1f}</div><div class='stat-label'>平均度数</div></div>",
            f"<div class='stat-card'><div class='stat-value'>{network_stats.get('density', 0):.3f}</div><div class='stat-label'>网络密度</div></div>",
            "</div>",
        ])

    # 风险统计
    if risk_summary:
        html_parts.extend([
            "<h2>⚠️ 风险统计</h2>",
            "<div class='stat-cards'>",
            f"<div class='stat-card'><div class='stat-value'>{risk_summary.get('low_risk', 0)}</div><div class='stat-label'>低风险</div></div>",
            f"<div class='stat-card'><div class='stat-value'>{risk_summary.get('medium_risk', 0)}</div><div class='stat-label'>中风险</div></div>",
            f"<div class='stat-card'><div class='stat-value'>{risk_summary.get('high_risk', 0)}</div><div class='stat-label'>高风险</div></div>",
            f"<div class='stat-card'><div class='stat-value'>{risk_summary.get('critical_risk', 0)}</div><div class='stat-label'>极高风险</div></div>",
            "</div>",
        ])

    # 高风险接触对表格
    if risk_pairs:
        html_parts.extend([
            "<h2>🚨 高风险接触对（前20）</h2>",
            "<table>",
            "<thead><tr>",
            "<th>风险等级</th><th>设备A</th><th>设备B</th><th>累计时长(min)</th>",
            "<th>接触次数</th><th>患者-医护</th>",
            "</tr></thead><tbody>",
        ])

        for p in risk_pairs[:20]:
            badge_class = {
                RiskLevel.LOW: "badge-low",
                RiskLevel.MEDIUM: "badge-medium",
                RiskLevel.HIGH: "badge-high",
                RiskLevel.CRITICAL: "badge-critical",
            }.get(p.risk_level, "badge-low")

            level_text = {
                RiskLevel.LOW: "低",
                RiskLevel.MEDIUM: "中",
                RiskLevel.HIGH: "高",
                RiskLevel.CRITICAL: "极高",
            }.get(p.risk_level, "低")

            html_parts.append("<tr>")
            html_parts.append(f"<td><span class='badge {badge_class}'>{level_text}</span></td>")
            html_parts.append(f"<td>{p.device_a[:16]}...</td>")
            html_parts.append(f"<td>{p.device_b[:16]}...</td>")
            html_parts.append(f"<td>{p.total_duration_minutes:.1f}</td>")
            html_parts.append(f"<td>{p.contact_count}</td>")
            html_parts.append(f"<td>{'是' if p.is_patient_staff else '否'}</td>")
            html_parts.append("</tr>")

        html_parts.append("</tbody></table>")

    # 页脚
    html_parts.extend([
        "<div class='footer'>",
        f"<p>报告生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>",
        "<p>由 Infection Contact Network Inferrer 生成</p>",
        "</div>",
        "</div>",
        "</body>",
        "</html>",
    ])

    return "\n".join(html_parts).encode("utf-8")