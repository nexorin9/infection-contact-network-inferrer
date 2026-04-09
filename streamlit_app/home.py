"""
Streamlit Home Page - 主页仪表盘

实现文件上传、数据预览、基本统计展示。
"""

import streamlit as st

# 导入项目模块
import sys
from pathlib import Path

# 将项目根目录添加到路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.mock_ap_log_generator import generate_ap_log
from src.ap_log_parser import APLogParser


def init_session_state():
    """初始化 Session State"""
    if "ap_log_df" not in st.session_state:
        st.session_state.ap_log_df = None
    if "detected_format" not in st.session_state:
        st.session_state.detected_format = None
    if "field_mapping" not in st.session_state:
        st.session_state.field_mapping = None
    if "file_name" not in st.session_state:
        st.session_state.file_name = None


def render_page_config():
    """渲染页面配置"""
    st.set_page_config(
        page_title="院感接触网络重建工具",
        page_icon="🏥",
        layout="wide",
        initial_sidebar_state="expanded",
    )


def render_header():
    """渲染页面标题"""
    st.title("🏥 院感接触网络重建工具")
    st.markdown(
        "基于Wi-Fi AP认证日志，自动重建患者与医护人员之间的时空接触网络"
    )
    st.divider()


def render_file_upload() -> tuple:
    """渲染文件上传区域

    Returns:
        (DataFrame, format_info) 或 (None, None)
    """
    st.subheader("📂 数据上传")

    col1, col2 = st.columns([3, 1])

    with col1:
        uploaded_file = st.file_uploader(
            "上传AP日志文件",
            type=["csv", "json"],
            help="支持 CSV 或 JSON 格式的AP日志文件",
        )

    with col2:
        st.write("")
        st.write("")
        generate_sample = st.button("🎲 生成示例数据", help="使用Mock数据快速体验")

    if generate_sample:
        with st.spinner("正在生成示例数据..."):
            df = generate_ap_log(
                n_devices=100,
                n_aps=10,
                time_range_hours=24,
                overlap_rate=0.3,
                seed=42,
            )
        st.session_state.ap_log_df = df
        st.session_state.detected_format = "mock"
        st.session_state.field_mapping = {
            "ap_mac": "ap_mac",
            "device_mac": "device_mac",
            "device_type": "device_type",
            "location": "location",
            "associate_time": "associate_time",
            "disassociate_time": "disassociate_time",
        }
        st.session_state.file_name = "sample_ap_log.csv"
        st.success("示例数据已生成！")
        return df, {"detected_format": "mock", "field_mapping": {}}

    if uploaded_file is not None:
        st.session_state.file_name = uploaded_file.name

        try:
            parser = APLogParser()

            if uploaded_file.name.endswith(".json"):
                import json as json_lib
                import tempfile

                # 保存上传文件到临时文件
                with tempfile.NamedTemporaryFile(
                    mode="w", suffix=".json", delete=False, encoding="utf-8"
                ) as f:
                    content = uploaded_file.getvalue().decode("utf-8")
                    json_lib.dump(json_lib.loads(content), f)
                    temp_path = f.name

                df = parser.parse_json(temp_path)

                # 清理临时文件
                Path(temp_path).unlink()
            else:
                import tempfile

                # 保存上传文件到临时文件
                with tempfile.NamedTemporaryFile(
                    mode="w", suffix=".csv", delete=False, encoding="utf-8"
                ) as f:
                    f.write(uploaded_file.getvalue().decode("utf-8"))
                    temp_path = f.name

                df = parser.parse_csv(temp_path)

                # 清理临时文件
                Path(temp_path).unlink()

            st.session_state.ap_log_df = df
            st.session_state.detected_format = parser.detected_format
            st.session_state.field_mapping = parser.field_mapping

            format_info = parser.get_format_info()
            st.success(f"文件解析成功！检测格式：{format_info['detected_format']}")

            return df, format_info

        except Exception as e:
            st.error(f"文件解析失败：{str(e)}")
            return None, None

    return None, None


def render_data_preview(df) -> bool:
    """渲染数据预览区域

    Args:
        df: AP日志 DataFrame

    Returns:
        是否成功渲染
    """
    if df is None or df.empty:
        return False

    st.subheader("📋 数据预览")

    # 标签页切换
    tab1, tab2 = st.tabs(["数据表格", "数据信息"])

    with tab1:
        st.markdown(f"**前10行数据**（共 {len(df)} 行）")
        st.dataframe(df.head(10), use_container_width=True)

    with tab2:
        col1, col2 = st.columns(2)

        with col1:
            st.markdown("**列信息**")
            col_info = []
            for col in df.columns:
                col_info.append({
                    "列名": col,
                    "类型": str(df[col].dtype),
                    "非空数量": df[col].count(),
                    "示例值": str(df[col].iloc[0]) if len(df) > 0 else "",
                })
            st.dataframe(col_info, use_container_width=True)

        with col2:
            st.markdown("**基本统计**")
            st.write(f"- 总记录数：{len(df)}")
            st.write(f"- 列数：{len(df.columns)}")
            st.write("- 时间范围：")
            if "associate_time" in df.columns:
                times = df["associate_time"].dropna()
                if len(times) > 0:
                    try:
                        min_time = times.min()
                        max_time = times.max()
                        if hasattr(min_time, "strftime"):
                            st.write(f"  - 开始：{min_time}")
                            st.write(f"  - 结束：{max_time}")
                        else:
                            st.write(f"  - {min_time} ~ {max_time}")
                    except Exception:
                        st.write("  - 无法解析时间")

    return True


def calculate_basic_stats(df) -> dict:
    """计算基本统计信息

    Args:
        df: AP日志 DataFrame

    Returns:
        统计信息字典
    """
    stats = {
        "n_devices": 0,
        "n_aps": 0,
        "n_records": 0,
        "n_patients": 0,
        "n_staff": 0,
        "avg_duration_minutes": 0.0,
    }

    if df is None or df.empty:
        return stats

    # 设备数
    if "device_mac" in df.columns:
        stats["n_devices"] = df["device_mac"].nunique()

    # AP数
    if "ap_mac" in df.columns:
        stats["n_aps"] = df["ap_mac"].nunique()

    # 记录数
    stats["n_records"] = len(df)

    # 患者/医护数量
    if "device_type" in df.columns:
        stats["n_patients"] = len(df[df["device_type"] == "患者"]["device_mac"].unique())
        stats["n_staff"] = len(df[df["device_type"] == "医护"]["device_mac"].unique())

    # 平均接触时长
    if "associate_time" in df.columns and "disassociate_time" in df.columns:
        try:
            durations = []
            for _, row in df.iterrows():
                if pd.notna(row["associate_time"]) and pd.notna(
                    row["disassociate_time"]
                ):
                    try:
                        start = row["associate_time"]
                        end = row["disassociate_time"]
                        if hasattr(start, "total_seconds"):
                            duration_min = (end - start).total_seconds() / 60
                        else:
                            # 尝试解析
                            if isinstance(start, str):
                                start = pd.to_datetime(start)
                            if isinstance(end, str):
                                end = pd.to_datetime(end)
                            duration_min = (end - start).total_seconds() / 60
                        if duration_min > 0:
                            durations.append(duration_min)
                    except Exception:
                        pass

            if durations:
                stats["avg_duration_minutes"] = sum(durations) / len(durations)
        except Exception:
            pass

    return stats


def render_statistics_cards(stats: dict):
    """渲染统计卡片

    Args:
        stats: 统计信息字典
    """
    st.subheader("📊 基本统计")

    col1, col2, col3, col4, col5 = st.columns(5)

    with col1:
        st.metric(
            label="设备总数",
            value=f"{stats['n_devices']}",
            help="日志中唯一设备MAC数量",
        )

    with col2:
        st.metric(
            label="AP总数",
            value=f"{stats['n_aps']}",
            help="日志中唯一AP MAC数量",
        )

    with col3:
        st.metric(
            label="总记录数",
            value=f"{stats['n_records']}",
            help="日志记录总条数",
        )

    with col4:
        st.metric(
            label="患者数",
            value=f"{stats['n_patients']}",
            help="标记为患者的设备数",
        )

    with col5:
        st.metric(
            label="平均连接时长",
            value=f"{stats['avg_duration_minutes']:.1f} min",
            help="设备平均连接AP时长（分钟）",
        )


def render_contact_stats_placeholder():
    """渲染接触统计占位区域（当无数据时）"""
    st.subheader("📊 基本统计")
    st.info("请上传AP日志文件或生成示例数据以查看统计信息")


def render_format_info(format_info: dict):
    """渲染格式检测信息

    Args:
        format_info: 格式信息字典
    """
    if not format_info or format_info.get("detected_format") == "mock":
        return

    st.subheader("🔍 格式检测信息")
    col1, col2 = st.columns(2)

    with col1:
        st.write(f"**检测格式**：{format_info.get('detected_format', 'unknown')}")

    with col2:
        field_mapping = format_info.get("field_mapping", {})
        if field_mapping:
            st.write("**字段映射**：")
            for std_field, original_field in field_mapping.items():
                st.write(f"  - {std_field} ← {original_field}")


# pd 引用需要在函数外
import pandas as pd


def main():
    """主页入口"""
    render_page_config()
    init_session_state()
    render_header()

    # 尝试从 session state 获取已有数据
    df = st.session_state.ap_log_df
    format_info = None

    if df is not None:
        format_info = {
            "detected_format": st.session_state.detected_format,
            "field_mapping": st.session_state.field_mapping,
        }

    # 文件上传
    uploaded_df, uploaded_format_info = render_file_upload()

    if uploaded_df is not None:
        df = uploaded_df
        format_info = uploaded_format_info

    # 渲染统计信息
    if df is not None and not df.empty:
        stats = calculate_basic_stats(df)
        render_statistics_cards(stats)
        st.divider()
        render_format_info(format_info)
        st.divider()
        render_data_preview(df)
    else:
        # 无数据时显示引导信息
        st.divider()
        col1, col2 = st.columns([1, 1])
        with col1:
            st.subheader("📋 数据预览")
            st.info("请上传AP日志文件或生成示例数据以预览数据")
        with col2:
            render_contact_stats_placeholder()

        # 显示快速开始指南
        st.divider()
        st.subheader("🚀 快速开始")
        col1, col2, col3 = st.columns(3)

        with col1:
            st.markdown("**1. 上传数据**")
            st.markdown("上传您的CSV或JSON格式AP日志文件")
            st.markdown("支持 Ruijie/Huawei/H3C/Aruba 等主流格式")

        with col2:
            st.markdown("**2. 自动解析**")
            st.markdown("系统会自动检测数据格式并映射字段")
            st.markdown("无需手动配置即可查看统计信息")

        with col3:
            st.markdown("**3. 分析与导出**")
            st.markdown("使用左侧导航栏切换到各分析页面")
            st.markdown("支持接触网络可视化、风险分析、报告导出")


if __name__ == "__main__":
    main()
