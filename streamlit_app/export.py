"""
Streamlit Export Page - 报告导出页面

实现报告格式选择、内容选择、下载按钮和预览面板。
"""

import streamlit as st
import sys
from pathlib import Path

# 将项目根目录添加到路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from streamlit_app.export_generators import (
    generate_csv_report,
    generate_json_report,
    generate_html_report,
)


def render_page_config():
    """渲染页面配置"""
    st.set_page_config(
        page_title="报告导出 - 院感接触网络重建工具",
        page_icon="🏥",
        layout="wide",
        initial_sidebar_state="expanded",
    )


def init_session_state():
    """初始化 Session State"""
    if "ap_log_df" not in st.session_state:
        st.session_state.ap_log_df = None
    if "contacts" not in st.session_state:
        st.session_state.contacts = None
    if "network_builder" not in st.session_state:
        st.session_state.network_builder = None
    if "risk_detector" not in st.session_state:
        st.session_state.risk_detector = None
    if "field_mapping" not in st.session_state:
        st.session_state.field_mapping = None


def check_data_availability():
    """检查数据是否可用

    Returns:
        tuple: (contacts, network_builder, risk_detector) 或 (None, None, None)
    """
    from src.contact_engine import detect_contacts
    from src.contact_network_builder import ContactNetworkBuilder
    from src.risk_detector import RiskDetector

    if st.session_state.ap_log_df is None:
        return None, None, None

    df = st.session_state.ap_log_df

    # 如果已有分析结果，直接返回
    if (st.session_state.contacts is not None and
        st.session_state.network_builder is not None and
        st.session_state.risk_detector is not None):
        return (
            st.session_state.contacts,
            st.session_state.network_builder,
            st.session_state.risk_detector,
        )

    # 需要重新分析
    field_mapping = st.session_state.field_mapping or {}

    # 提取标准字段
    ap_log_df = df.copy()
    if field_mapping:
        ap_log_df = ap_log_df.rename(columns=field_mapping)

    # 确保必要字段存在
    required_fields = ["ap_mac", "device_mac", "associate_time", "disassociate_time"]
    for field in required_fields:
        if field not in ap_log_df.columns:
            st.error(f"缺少必要字段：{field}")
            return None, None, None

    # 检测接触事件
    contacts = detect_contacts(ap_log_df, threshold_minutes=30.0)

    # 构建网络
    network_builder = ContactNetworkBuilder()
    network_builder.build_network(contacts)

    # 风险检测
    risk_detector = RiskDetector()
    risk_detector.set_network(network_builder.get_network())

    # 设置设备类型
    if "device_type" in ap_log_df.columns:
        device_types = dict(zip(ap_log_df["device_mac"], ap_log_df["device_type"]))
        risk_detector.set_device_types(device_types)

    # 缓存结果
    st.session_state.contacts = contacts
    st.session_state.network_builder = network_builder
    st.session_state.risk_detector = risk_detector

    return contacts, network_builder, risk_detector


def render_header():
    """渲染页面标题"""
    st.title("📥 报告导出")
    st.markdown("选择报告格式和内容，一键生成并下载分析报告")
    st.divider()


def render_format_selection():
    """渲染报告格式选择

    Returns:
        str: 选择的格式 (csv, json, html)
    """
    st.subheader("📋 报告格式")

    format_options = ["CSV（接触清单）", "JSON（风险报告）", "HTML（完整报告）"]
    selected = st.radio(
        "选择报告格式",
        format_options,
        index=0,
        horizontal=True,
        help="CSV: 包含所有接触事件列表\nJSON: 包含风险分析结果\nHTML: 可视化的完整报告",
    )

    if "CSV" in selected:
        return "csv"
    elif "JSON" in selected:
        return "json"
    else:
        return "html"


def render_content_selection():
    """渲染报告内容选择

    Returns:
        dict: 报告内容配置
    """
    st.subheader("📦 报告内容")

    content_config = {
        "contact_list": True,
        "risk_analysis": True,
        "network_stats": True,
    }

    col1, col2, col3 = st.columns(3)

    with col1:
        content_config["contact_list"] = st.checkbox(
            "接触清单",
            value=True,
            help="包含所有接触事件明细",
        )

    with col2:
        content_config["risk_analysis"] = st.checkbox(
            "风险分析",
            value=True,
            help="包含高风险接触对清单和统计",
        )

    with col3:
        content_config["network_stats"] = st.checkbox(
            "网络统计",
            value=True,
            help="包含接触网络基本统计",
        )

    return content_config


def render_preview_panel(format_type, content):
    """渲染预览面板

    Args:
        format_type: 格式类型 (csv, json, html)
        content: 报告内容
    """
    st.subheader("👁️ 报告预览")

    if format_type == "csv":
        if content is not None:
            tab1, tab2 = st.tabs(["数据表格", "原始内容"])
            import pandas as pd

            with tab1:
                if isinstance(content, bytes):
                    try:
                        df = pd.read_csv(pd.io.common.BytesIO(content))
                        st.markdown(f"**接触事件列表**（共 {len(df)} 条）")
                        st.dataframe(df.head(50), use_container_width=True)
                    except Exception:
                        st.info("无法解析CSV数据")
                elif hasattr(content, "head"):
                    st.markdown(f"**接触事件列表**（共 {len(content)} 条）")
                    st.dataframe(content.head(50), use_container_width=True)

            with tab2:
                if isinstance(content, bytes):
                    try:
                        st.code(content.decode("utf-8-sig")[:2000], language="csv", height=300)
                    except Exception:
                        st.code(str(content)[:2000], language="csv", height=300)
                else:
                    st.code(str(content)[:2000], language="csv", height=300)

    elif format_type == "json":
        if content is not None:
            tab1, tab2 = st.tabs(["结构化视图", "原始内容"])

            with tab1:
                import json
                try:
                    data = json.loads(content.decode("utf-8")) if isinstance(content, bytes) else json.loads(content)

                    col1, col2, col3, col4 = st.columns(4)

                    with col1:
                        st.metric("生成时间", data.get("generated_at", "N/A")[:19] if data.get("generated_at") else "N/A")
                    with col2:
                        network_stats = data.get("network_stats", {})
                        st.metric("设备节点", network_stats.get("num_nodes", 0))
                    with col3:
                        st.metric("接触对", network_stats.get("num_edges", 0))
                    with col4:
                        risk_pairs = data.get("risk_pairs", [])
                        st.metric("风险对数量", len(risk_pairs))

                    if "summary" in data:
                        summary = data["summary"]
                        st.markdown("**风险统计摘要**")
                        risk_col1, risk_col2, risk_col3, risk_col4 = st.columns(4)

                        with risk_col1:
                            st.metric("低风险", summary.get("low_risk", 0))
                        with risk_col2:
                            st.metric("中风险", summary.get("medium_risk", 0))
                        with risk_col3:
                            st.metric("高风险", summary.get("high_risk", 0))
                        with risk_col4:
                            st.metric("极高风险", summary.get("critical_risk", 0))
                except Exception as e:
                    st.info(f"无法解析JSON: {e}")

            with tab2:
                try:
                    json_str = content.decode("utf-8")[:2000] if isinstance(content, bytes) else str(content)[:2000]
                    st.code(json_str, language="json", height=400)
                except Exception:
                    st.code(str(content)[:2000], language="json", height=400)

    elif format_type == "html":
        if content:
            tab1, tab2 = st.tabs(["HTML预览", "原始内容"])

            with tab1:
                st.info("HTML 报告可在浏览器中打开查看完整效果")
                st.markdown(f"**HTML 内容大小**: {len(content):,} 字符")

            with tab2:
                try:
                    html_str = content.decode("utf-8")[:2000] if isinstance(content, bytes) else str(content)[:2000]
                    st.code(html_str + "..." if len(content) > 2000 else html_str, language="html", height=400)
                except Exception:
                    st.code(str(content)[:2000], language="html", height=400)


def render_no_data_message():
    """渲染无数据时的提示"""
    st.subheader("📥 报告生成")
    st.info("请先在「数据上传」页面加载AP日志数据，或生成示例数据")
    st.markdown("""
    **快速开始：**
    1. 前往「数据上传」页面，上传AP日志文件或点击「🎲 生成示例数据」
    2. 返回此页面，选择报告格式和内容
    3. 点击下载按钮获取报告
    """)


def main():
    """报告导出页面入口"""
    render_page_config()
    init_session_state()
    render_header()

    # 检查数据可用性
    contacts, network_builder, risk_detector = check_data_availability()

    if contacts is None and st.session_state.ap_log_df is None:
        render_no_data_message()
        return

    # 报告生成区域
    st.subheader("📥 报告生成")

    col_format, col_content = st.columns([1, 1])

    with col_format:
        format_type = render_format_selection()

    with col_content:
        content_config = render_content_selection()

    st.divider()

    # 获取报告生成器
    from src.report_generator import ReportGenerator
    report_gen = ReportGenerator()

    # 生成和预览
    col_btn1, col_btn2 = st.columns([1, 1])

    with col_btn1:
        generate_btn = st.button("🔄 生成报告", use_container_width=True, type="primary")

    with col_btn2:
        download_btn = st.button("📥 下载报告", use_container_width=True, type="secondary")

    generated_content = None

    # 生成报告
    if generate_btn or download_btn:
        if contacts is None:
            st.warning("正在分析数据，请稍候...")
            contacts, network_builder, risk_detector = check_data_availability()

        if contacts is not None:
            with st.spinner("正在生成报告..."):
                if format_type == "csv":
                    generated_content = generate_csv_report(report_gen, contacts)
                elif format_type == "json":
                    generated_content = generate_json_report(
                        report_gen,
                        network_builder if content_config.get("network_stats") else None,
                        risk_detector if content_config.get("risk_analysis") else None,
                        contacts if content_config.get("contact_list") else None,
                    )
                else:
                    generated_content = generate_html_report(
                        report_gen,
                        network_builder if content_config.get("network_stats") else None,
                        risk_detector if content_config.get("risk_analysis") else None,
                        contacts if content_config.get("contact_list") else None,
                    )

            st.success("报告生成成功！")

            # 显示预览
            render_preview_panel(format_type, generated_content)

            # 缓存生成的内容
            st.session_state.generated_report_content = generated_content
            st.session_state.generated_report_format = format_type

    # 下载功能
    if download_btn and generated_content is not None:
        import datetime

        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"infection_contact_report_{timestamp}.{format_type}"

        if format_type == "csv":
            st.download_button(
                label="📥 下载 CSV",
                data=generated_content,
                file_name=filename,
                mime="text/csv",
                use_container_width=True,
            )
        elif format_type == "json":
            st.download_button(
                label="📥 下载 JSON",
                data=generated_content,
                file_name=filename,
                mime="application/json",
                use_container_width=True,
            )
        else:
            st.download_button(
                label="📥 下载 HTML",
                data=generated_content,
                file_name=filename,
                mime="text/html",
                use_container_width=True,
            )

    # 显示已生成报告的下载链接
    if "generated_report_content" in st.session_state and st.session_state.generated_report_content:
        if not download_btn:
            with st.expander("📥 已生成的报告"):
                import datetime

                timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
                saved_format = st.session_state.get("generated_report_format", "csv")
                filename = f"infection_contact_report_{timestamp}.{saved_format}"
                content = st.session_state.generated_report_content

                if saved_format == "csv":
                    st.download_button(
                        label=f"📥 下载 {filename}",
                        data=content,
                        file_name=filename,
                        mime="text/csv",
                    )
                elif saved_format == "json":
                    st.download_button(
                        label=f"📥 下载 {filename}",
                        data=content,
                        file_name=filename,
                        mime="application/json",
                    )
                elif saved_format == "html":
                    st.download_button(
                        label=f"📥 下载 {filename}",
                        data=content,
                        file_name=filename,
                        mime="text/html",
                    )

    # 显示报告说明
    st.divider()
    with st.expander("📖 报告格式说明"):
        st.markdown("""
        ### CSV 报告（接触清单）

        包含所有接触事件的详细列表，字段包括：
        - `device_a`: 设备A的MAC地址
        - `device_b`: 设备B的MAC地址
        - `ap_mac`: 相遇时的AP MAC地址
        - `location`: 相遇地点
        - `start_time`: 相遇开始时间
        - `end_time`: 相遇结束时间
        - `duration_minutes`: 相遇持续时长（分钟）

        ### JSON 报告（风险报告）

        包含完整的风险分析结果，结构包括：
        - `generated_at`: 报告生成时间
        - `summary`: 风险统计摘要
        - `thresholds`: 当前使用的阈值配置
        - `risk_pairs`: 高风险接触对列表（按风险等级降序）
        - `network_stats`: 接触网络基本统计

        ### HTML 报告（完整报告）

        可在浏览器中打开的完整分析报告，包含：
        - 网络概览统计卡片
        - 风险统计摘要
        - 高风险接触对清单表格
        - 接触事件明细
        - 美观的可视化样式
        """)


if __name__ == "__main__":
    main()