"""
Report Generator - 报告生成器

生成多格式报告（CSV、JSON、HTML）
用于院感溯源调查的接触网络分析结果输出
"""

from datetime import datetime
from pathlib import Path
from typing import Optional

import pandas as pd

from .contact_engine import ContactEvent, contacts_to_dataframe
from .contact_network_builder import ContactNetworkBuilder
from .risk_detector import RiskDetector, RiskLevel


class ReportGenerator:
    """
    报告生成器

    支持生成多格式报告：
    - CSV: 接触对清单
    - JSON: 高风险接触报告
    - HTML: 可下载的完整报告
    """

    def __init__(
        self,
        network_builder: Optional[ContactNetworkBuilder] = None,
        risk_detector: Optional[RiskDetector] = None,
    ):
        """
        初始化报告生成器

        Args:
            network_builder: 接触网络构建器（可选）
            risk_detector: 风险检测器（可选）
        """
        self._network_builder = network_builder
        self._risk_detector = risk_detector
        self._generated_at: Optional[datetime] = None

    def set_network_builder(self, builder: ContactNetworkBuilder) -> None:
        """设置网络构建器"""
        self._network_builder = builder

    def set_risk_detector(self, detector: RiskDetector) -> None:
        """设置风险检测器"""
        self._risk_detector = detector

    def _ensure_generated_at(self) -> None:
        """记录报告生成时间"""
        if self._generated_at is None:
            self._generated_at = datetime.now()

    def generate_contact_list_report(
        self,
        contacts: list[ContactEvent],
        output_path: Optional[str] = None,
        include_metadata: bool = True,
    ) -> pd.DataFrame:
        """
        生成接触对清单报告（CSV）

        Args:
            contacts: 接触事件列表
            output_path: 输出文件路径（可选）
            include_metadata: 是否包含报告元数据

        Returns:
            接触对清单 DataFrame
        """
        self._ensure_generated_at()

        if not contacts:
            df = pd.DataFrame(
                columns=[
                    "device_a",
                    "device_b",
                    "ap_mac",
                    "location",
                    "start_time",
                    "end_time",
                    "duration_minutes",
                ]
            )
        else:
            df = contacts_to_dataframe(contacts)

        # 添加报告生成时间
        if include_metadata:
            df.attrs["generated_at"] = self._generated_at.isoformat()
            df.attrs["total_events"] = len(contacts)

        # 输出到文件
        if output_path:
            path = Path(output_path)
            path.parent.mkdir(parents=True, exist_ok=True)

            # CSV 不支持 attrs，先去除
            df_out = df.copy()
            df_out.attrs = {}
            df_out.to_csv(path, index=False, encoding="utf-8-sig")

        return df

    def generate_risk_report(
        self,
        min_level: RiskLevel = RiskLevel.LOW,
        output_path: Optional[str] = None,
    ) -> dict:
        """
        生成高风险接触报告（JSON）

        Args:
            min_level: 最低风险等级阈值（默认LOW）
            output_path: 输出文件路径（可选）

        Returns:
            包含统计摘要和高风险接触对列表的字典
        """
        self._ensure_generated_at()

        if self._risk_detector is None:
            return {
                "error": "Risk detector not set",
                "generated_at": self._generated_at.isoformat() if self._generated_at else None,
            }

        risk_pairs = self._risk_detector.detect_high_risk_pairs(min_level=min_level)
        summary = self._risk_detector.get_risk_summary()

        report = {
            "generated_at": self._generated_at.isoformat() if self._generated_at else None,
            "summary": summary,
            "thresholds": {
                "total_duration_low": 60.0,
                "total_duration_medium": 180.0,
                "total_duration_high": 360.0,
                "total_duration_critical": 720.0,
                "contact_count_low": 5,
                "contact_count_medium": 15,
                "contact_count_high": 30,
                "contact_count_critical": 50,
                "single_duration_low": 30.0,
                "single_duration_medium": 60.0,
                "single_duration_high": 120.0,
                "single_duration_critical": 240.0,
                "patient_staff_multiplier": 2.0,
            },
            "risk_pairs": [p.to_dict() for p in risk_pairs],
        }

        # 添加网络统计
        if self._network_builder is not None:
            try:
                stats = self._network_builder.get_network_stats()
                report["network_stats"] = {
                    "num_nodes": stats.num_nodes,
                    "num_edges": stats.num_edges,
                    "avg_degree": round(stats.avg_degree, 2),
                    "avg_weight": round(stats.avg_weight, 2),
                    "max_degree": stats.max_degree,
                    "max_weight": round(stats.max_weight, 2),
                    "density": round(stats.density, 4),
                }
            except ValueError:
                pass

        # 输出到文件
        if output_path:
            import json

            path = Path(output_path)
            path.parent.mkdir(parents=True, exist_ok=True)

            with open(path, "w", encoding="utf-8") as f:
                json.dump(report, f, ensure_ascii=False, indent=2)

        return report

    def generate_html_report(
        self,
        contacts: list[ContactEvent],
        output_path: Optional[str] = None,
        title: str = "院感接触网络分析报告",
    ) -> str:
        """
        生成可下载HTML报告

        Args:
            contacts: 接触事件列表
            output_path: 输出文件路径（可选）
            title: 报告标题

        Returns:
            HTML报告内容字符串
        """
        self._ensure_generated_at()

        # 收集统计数据
        df_contacts = contacts_to_dataframe(contacts) if contacts else pd.DataFrame()

        # 网络统计
        network_stats = None
        if self._network_builder is not None:
            try:
                stats = self._network_builder.get_network_stats()
                network_stats = {
                    "num_nodes": stats.num_nodes,
                    "num_edges": stats.num_edges,
                    "avg_degree": round(stats.avg_degree, 2),
                    "avg_weight": round(stats.avg_weight, 2),
                    "max_degree": stats.max_degree,
                    "max_weight": round(stats.max_weight, 2),
                    "density": round(stats.density, 4),
                }
            except ValueError:
                pass

        # 风险统计
        risk_summary = None
        risk_pairs = []
        if self._risk_detector is not None:
            risk_summary = self._risk_detector.get_risk_summary()
            risk_pairs = self._risk_detector.detect_high_risk_pairs(min_level=RiskLevel.LOW)

        # 生成HTML
        html_parts = [
            "<!DOCTYPE html>",
            "<html lang='zh-CN'>",
            "<head>",
            "<meta charset='UTF-8'>",
            "<meta name='viewport' content='width=device-width, initial-scale=1.0'>",
            f"<title>{title}</title>",
            "<style>",
            "body { font-family: 'Microsoft YaHei', Arial, sans-serif; margin: 40px; background: #f5f5f5; }",
            ".container { max-width: 1200px; margin: 0 auto; background: white; padding: 30px; border-radius: 8px; box-shadow: 0 2px 10px rgba(0,0,0,0.1); }",
            "h1 { color: #333; border-bottom: 3px solid #1890ff; padding-bottom: 15px; }",
            "h2 { color: #444; margin-top: 30px; border-left: 4px solid #1890ff; padding-left: 12px; }",
            ".meta { color: #888; font-size: 14px; margin-bottom: 30px; }",
            ".stats-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 20px; margin: 20px 0; }",
            ".stat-card { background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding: 20px; border-radius: 8px; text-align: center; }",
            ".stat-card.green { background: linear-gradient(135deg, #11998e 0%, #38ef7d 100%); }",
            ".stat-card.orange { background: linear-gradient(135deg, #f093fb 0%, #f5576c 100%); }",
            ".stat-card.red { background: linear-gradient(135deg, #fa709a 0%, #fee140 100%); }",
            ".stat-value { font-size: 32px; font-weight: bold; margin: 10px 0; }",
            ".stat-label { font-size: 14px; opacity: 0.9; }",
            "table { width: 100%; border-collapse: collapse; margin: 20px 0; }",
            "th { background: #1890ff; color: white; padding: 12px 8px; text-align: left; }",
            "td { padding: 10px 8px; border-bottom: 1px solid #eee; }",
            "tr:hover { background: #f5f5f5; }",
            ".risk-low { color: #52c41a; font-weight: bold; }",
            ".risk-medium { color: #faad14; font-weight: bold; }",
            ".risk-high { color: #f5222d; font-weight: bold; }",
            ".risk-critical { color: #72000e; background: #fff1f0; font-weight: bold; }",
            ".badge { display: inline-block; padding: 2px 8px; border-radius: 4px; font-size: 12px; }",
            ".badge-patient { background: #fff1f0; color: #cf1322; }",
            ".badge-staff { background: #e6f7ff; color: #1890ff; }",
            ".badge-ps { background: #fff7e6; color: #fa8c16; }",
            "footer { margin-top: 40px; padding-top: 20px; border-top: 1px solid #eee; color: #888; font-size: 12px; text-align: center; }",
            "</style>",
            "</head>",
            "<body>",
            "<div class='container'>",
            f"<h1>{title}</h1>",
            f"<p class='meta'>生成时间：{self._generated_at.strftime('%Y-%m-%d %H:%M:%S') if self._generated_at else ''}</p>",
        ]

        # 网络统计部分
        if network_stats:
            html_parts.extend([
                "<h2>接触网络概览</h2>",
                "<div class='stats-grid'>",
                f"<div class='stat-card'><div class='stat-label'>设备节点数</div><div class='stat-value'>{network_stats['num_nodes']}</div></div>",
                f"<div class='stat-card green'><div class='stat-label'>接触对数量</div><div class='stat-value'>{network_stats['num_edges']}</div></div>",
                f"<div class='stat-card orange'><div class='stat-label'>平均度数</div><div class='stat-value'>{network_stats['avg_degree']}</div></div>",
                f"<div class='stat-card red'><div class='stat-label'>平均接触时长(分钟)</div><div class='stat-value'>{network_stats['avg_weight']:.1f}</div></div>",
                "</div>",
            ])

        # 风险统计部分
        if risk_summary:
            html_parts.extend([
                "<h2>风险统计摘要</h2>",
                "<div class='stats-grid'>",
                f"<div class='stat-card'><div class='stat-label'>低风险</div><div class='stat-value'>{risk_summary['low_risk']}</div></div>",
                f"<div class='stat-card orange'><div class='stat-label'>中风险</div><div class='stat-value'>{risk_summary['medium_risk']}</div></div>",
                f"<div class='stat-card red'><div class='stat-label'>高风险</div><div class='stat-value'>{risk_summary['high_risk']}</div></div>",
                f"<div class='stat-card' style='background: linear-gradient(135deg, #000 0%, #434343 100%);'><div class='stat-label'>极高风险</div><div class='stat-value'>{risk_summary['critical_risk']}</div></div>",
                "</div>",
                f"<p>患者-医护接触对：<strong>{risk_summary['patient_staff_pairs']}</strong> 对</p>",
            ])

        # 高风险接触对表格
        if risk_pairs:
            html_parts.extend([
                "<h2>高风险接触对清单</h2>",
                "<p>按风险等级和评分降序排列</p>",
                "<table>",
                "<thead><tr>",
                "<th>设备A</th><th>设备B</th><th>风险等级</th>",
                "<th>累计时长(分钟)</th><th>接触次数</th><th>单次最长(分钟)</th>",
                "<th>类型</th><th>接触地点</th>",
                "</tr></thead><tbody>",
            ])

            for pair in risk_pairs[:100]:  # 最多显示100条
                risk_class = f"risk-{pair.risk_level.value}"
                type_badge = ""
                if pair.is_patient_staff:
                    type_badge = "<span class='badge badge-ps'>患者-医护</span>"
                elif "patient" in pair.locations or "staff" in str(pair.locations):
                    type_badge = "<span class='badge badge-patient'>患者</span>/<span class='badge badge-staff'>医护</span>"

                locations_str = ", ".join(pair.locations[:3])  # 最多显示3个地点
                if len(pair.locations) > 3:
                    locations_str += "..."

                html_parts.append("<tr>")
                html_parts.append(f"<td>{pair.device_a}</td>")
                html_parts.append(f"<td>{pair.device_b}</td>")
                html_parts.append(f"<td><span class='{risk_class}'>{pair.risk_level.value.upper()}</span></td>")
                html_parts.append(f"<td>{pair.total_duration_minutes:.1f}</td>")
                html_parts.append(f"<td>{pair.contact_count}</td>")
                html_parts.append(f"<td>{pair.max_single_duration_minutes:.1f}</td>")
                html_parts.append(f"<td>{type_badge}</td>")
                html_parts.append(f"<td>{locations_str}</td>")
                html_parts.append("</tr>")

            html_parts.append("</tbody></table>")
            if len(risk_pairs) > 100:
                html_parts.append(f"<p><em>（共 {len(risk_pairs)} 对，仅显示前100条）</em></p>")

        # 接触事件明细
        if not df_contacts.empty:
            html_parts.extend([
                "<h2>接触事件明细</h2>",
                f"<p>共 {len(df_contacts)} 条接触事件</p>",
                "<table>",
                "<thead><tr>",
                "<th>设备A</th><th>设备B</th><th>AP MAC</th><th>地点</th>",
                "<th>开始时间</th><th>结束时间</th><th>时长(分钟)</th>",
                "</tr></thead><tbody>",
            ])

            for _, row in df_contacts.head(200).iterrows():  # 最多显示200条
                start_str = row["start_time"]
                end_str = row["end_time"]
                if isinstance(start_str, str):
                    start_str = start_str[:19]
                if isinstance(end_str, str):
                    end_str = end_str[:19]

                html_parts.append("<tr>")
                html_parts.append(f"<td>{row['device_a']}</td>")
                html_parts.append(f"<td>{row['device_b']}</td>")
                html_parts.append(f"<td>{row['ap_mac']}</td>")
                html_parts.append(f"<td>{row.get('location', '未知')}</td>")
                html_parts.append(f"<td>{start_str}</td>")
                html_parts.append(f"<td>{end_str}</td>")
                html_parts.append(f"<td>{row['duration_minutes']:.1f}</td>")
                html_parts.append("</tr>")

            html_parts.append("</tbody></table>")
            if len(df_contacts) > 200:
                html_parts.append(f"<p><em>（共 {len(df_contacts)} 条，仅显示前200条）</em></p>")

        # 页脚
        html_parts.extend([
            "<footer>",
            "<p>院感接触网络重建工具 | Infection-Contact-Network-Inferrer</p>",
            "<p>基于Wi-Fi AP认证日志的时空共现分析</p>",
            "</footer>",
            "</div>",
            "</body>",
            "</html>",
        ])

        html_content = "\n".join(html_parts)

        # 输出到文件
        if output_path:
            path = Path(output_path)
            path.parent.mkdir(parents=True, exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                f.write(html_content)

        return html_content
