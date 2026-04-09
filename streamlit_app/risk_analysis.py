"""
Streamlit Risk Analysis Page - 高风险分析页面

实现风险阈值配置面板、高风险接触对表格、患者-医护接触统计、风险趋势时间线。
"""

import streamlit as st

import pandas as pd

# 导入项目模块
import sys
from pathlib import Path

project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.risk_detector import RiskDetector, RiskThresholds
from src.contact_network_builder import ContactNetworkBuilder
from streamlit_app.risk_analysis_components import (
    render_threshold_config_panel,
    render_risk_summary_cards,
    render_patient_staff_stats,
    render_high_risk_table,
    render_risk_trend_timeline,
)


def init_session_state():
    """初始化 Session State"""
    if "risk_detector" not in st.session_state:
        st.session_state.risk_detector = None
    if "risk_thresholds" not in st.session_state:
        st.session_state.risk_thresholds = RiskThresholds()
    if "high_risk_pairs" not in st.session_state:
        st.session_state.high_risk_pairs = []


def check_data_available() -> bool:
    """检查数据是否可用"""
    return (
        st.session_state.ap_log_df is not None
        and not st.session_state.ap_log_df.empty
    )


def build_risk_network(df: pd.DataFrame, threshold_minutes: float = 30.0):
    """构建接触网络并初始化风险检测器

    Args:
        df: AP日志 DataFrame
        threshold_minutes: 接触时间阈值（分钟）

    Returns:
        RiskDetector 实例
    """
    from src.contact_engine import detect_contacts

    # 检测接触事件
    events = detect_contacts(df, threshold_minutes=threshold_minutes)

    # 构建网络
    builder = ContactNetworkBuilder()
    builder.build_network(events)

    # 提取设备类型
    device_types = {}
    if "device_type" in df.columns:
        for _, row in df.drop_duplicates(subset=["device_mac"]).iterrows():
            device_types[row["device_mac"]] = row["device_type"]

    # 初始化风险检测器
    detector = RiskDetector(st.session_state.risk_thresholds)
    detector.set_network(builder.graph)
    detector.set_device_types(device_types)

    return detector, builder, events


def main():
    """主入口"""
    st.title("⚠️ 高风险分析")
    st.markdown("配置风险阈值、查看高风险接触对清单、分析患者-医护接触及趋势")
    st.divider()

    # 检查数据
    if not check_data_available():
        st.warning("⚠️ 请先在「首页」上传AP日志文件或生成示例数据")
        return

    # 初始化session state
    init_session_state()

    # 渲染阈值配置面板
    render_threshold_config_panel()
    st.divider()

    # 重新构建网络（如果需要）
    df = st.session_state.ap_log_df
    threshold_minutes = st.session_state.get("threshold_minutes", 30.0)

    if st.session_state.risk_detector is None:
        detector, builder, events = build_risk_network(df, threshold_minutes)
        st.session_state.risk_detector = detector
        st.session_state.contact_network = builder
        st.session_state.contact_events = events
    else:
        detector = st.session_state.risk_detector
        events = st.session_state.contact_events

    # 获取风险数据
    all_pairs = detector.detect_high_risk_pairs(include_non_risk=True)
    summary = detector.get_risk_summary()

    # 渲染统计卡片
    render_risk_summary_cards(summary)
    st.divider()

    # 患者-医护统计
    render_patient_staff_stats(detector)
    st.divider()

    # 风险趋势时间线
    render_risk_trend_timeline(events)
    st.divider()

    # 高风险接触对表格
    render_high_risk_table(all_pairs)


if __name__ == "__main__":
    main()