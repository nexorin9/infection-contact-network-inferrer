"""
Streamlit Main Entry - Streamlit 多页面应用主入口

整合所有页面，通过侧边栏导航切换。
页面顺序：首页 → 接触网络 → 风险分析 → 设备查询 → 报告导出 → 格式指南
"""

import streamlit as st

# 导入项目模块
import sys
from pathlib import Path

# 将项目根目录添加到路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))


def init_shared_session_state():
    """初始化各页面共享的 Session State"""
    if "ap_log_df" not in st.session_state:
        st.session_state.ap_log_df = None
    if "detected_format" not in st.session_state:
        st.session_state.detected_format = None
    if "field_mapping" not in st.session_state:
        st.session_state.field_mapping = None
    if "file_name" not in st.session_state:
        st.session_state.file_name = None
    if "contact_events" not in st.session_state:
        st.session_state.contact_events = None
    if "contact_network" not in st.session_state:
        st.session_state.contact_network = None
    if "network_stats" not in st.session_state:
        st.session_state.network_stats = None
    if "device_types" not in st.session_state:
        st.session_state.device_types = {}
    if "risk_detector" not in st.session_state:
        st.session_state.risk_detector = None
    if "risk_thresholds" not in st.session_state:
        from src.risk_detector import RiskThresholds
        st.session_state.risk_thresholds = RiskThresholds()
    if "high_risk_pairs" not in st.session_state:
        st.session_state.high_risk_pairs = []
    if "threshold_minutes" not in st.session_state:
        st.session_state.threshold_minutes = 30.0


# 页面配置
st.set_page_config(
    page_title="🏥 院感接触网络重建工具",
    page_icon="🏥",
    layout="wide",
    initial_sidebar_state="expanded",
)


# 初始化共享 session state
init_shared_session_state()


# 侧边栏导航
st.sidebar.title("🧭 导航")
st.sidebar.markdown("---")

# 页面列表
pages = {
    "🏠 首页": "home",
    "🕸️ 接触网络可视化": "network_view",
    "⚠️ 高风险分析": "risk_analysis",
    "🔍 设备查询": "device_query",
    "📥 报告导出": "export",
    "📋 格式适配指南": "format_guide",
}

# 选择页面
selected_page = st.sidebar.selectbox(
    "选择页面",
    list(pages.keys()),
    index=0,
)

st.sidebar.markdown("---")
st.sidebar.markdown("### ℹ️ 关于")
st.sidebar.info(
    "院感接触网络重建工具 v1.0\n\n"
    "基于Wi-Fi AP认证日志，自动重建患者与医护人员之间的时空接触网络，"
    "用于院感溯源调查。"
)

# 根据选择加载对应页面
page_module = pages[selected_page]

if page_module == "home":
    from streamlit_app import home
    home.main()

elif page_module == "network_view":
    from streamlit_app import network_view
    network_view.main()

elif page_module == "risk_analysis":
    from streamlit_app import risk_analysis
    risk_analysis.main()

elif page_module == "device_query":
    from streamlit_app import device_query
    device_query.main()

elif page_module == "export":
    from streamlit_app import export
    export.main()

elif page_module == "format_guide":
    from streamlit_app import format_guide
    format_guide.main()
