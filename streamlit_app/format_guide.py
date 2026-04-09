"""
Streamlit Format Guide Page - 多厂商适配说明页面

展示支持的AP日志格式，帮助用户适配不同厂商AP日志。
"""

import streamlit as st
import sys
from pathlib import Path
import yaml

# 将项目根目录添加到路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.mock_ap_log_generator import generate_ap_log


def init_session_state():
    """初始化 Session State"""
    if "mock_csv_data" not in st.session_state:
        st.session_state.mock_csv_data = None


def render_page_config():
    """渲染页面配置"""
    st.set_page_config(
        page_title="数据格式适配指南",
        page_icon="📋",
        layout="wide",
    )


def render_header():
    """渲染页面标题"""
    st.title("📋 数据格式适配指南")
    st.markdown("帮助您将不同厂商的Wi-Fi AP日志适配为本系统可处理的标准格式")
    st.divider()


def render_overview():
    """渲染支持的格式概览"""
    st.subheader("🏢 支持的AP日志格式")

    formats = {
        "Ruijie（锐捷）": {
            "description": "锐捷AP设备生成的日志格式",
            "typical_fields": ["ap-mac", "client-mac", "location", "assoc-time", "disassoc-time"],
            "example": "ap-mac,client-mac,location,assoc-time,disassoc-time\n00:11:22:33:44:55,AA:BB:CC:DD:EE:FF,三楼护士站,2024-01-15 08:00:00,2024-01-15 12:30:00",
        },
        "Huawei（华为）": {
            "description": "华为AP设备生成的日志格式",
            "typical_fields": ["ap-id", "sta-mac", "ap-name", "assoc-time", "last-disassoc-time"],
            "example": "ap-id,sta-mac,ap-name,assoc-time,last-disassoc-time\nAP-001,AA:BB:CC:DD:EE:FF,门诊大厅-AP01,2024-01-15 08:00:00,2024-01-15 12:30:00",
        },
        "H3C（华三）": {
            "description": "H3C AP设备生成的日志格式",
            "typical_fields": ["ap-mac", "client-mac", "ap-name", "assocbegin", "assocend"],
            "example": "ap-mac,client-mac,ap-name,assocbegin,assocend\n00:11:22:33:44:55,AA:BB:CC:DD:EE:FF,ICU-AP01,2024-01-15 08:00:00,2024-01-15 12:30:00",
        },
        "Aruba": {
            "description": "Aruba AP设备生成的日志格式",
            "typical_fields": ["ap-name", "client-mac", "ap-group", "assoc_time", "disassoc_time"],
            "example": "ap-name,client-mac,ap-group,assoc_time,disassoc_time\nFloor3-AP1,AA:BB:CC:DD:EE:FF,Zone-A,2024-01-15 08:00:00,2024-01-15 12:30:00",
        },
        "Generic CSV（通用）": {
            "description": "标准CSV格式，字段名可自定义",
            "typical_fields": ["ap_mac", "device_mac", "location", "associate_time", "disassociate_time"],
            "example": "ap_mac,device_mac,device_type,location,associate_time,disassociate_time\n00:11:22:33:44:55,AA:BB:CC:DD:EE:FF,患者,三楼护士站,2024-01-15 08:00:00,2024-01-15 12:30:00",
        },
    }

    cols = st.columns(2)
    for idx, (name, info) in enumerate(formats.items()):
        with cols[idx % 2]:
            with st.expander(f"**{name}**", expanded=(idx == 0)):
                st.markdown(f"**描述**：{info['description']}")
                st.markdown(f"**典型字段**：{', '.join(info['typical_fields'])}")
                st.markdown("**示例数据**：")
                st.code(info["example"], language="csv")


def render_standard_fields():
    """渲染标准字段说明"""
    st.subheader("📝 标准字段说明")

    col1, col2 = st.columns(2)

    with col1:
        st.markdown("**必需字段**（系统必须能识别的字段）")
        fields_required = [
            ("ap_mac", "AP设备的MAC地址", "00:11:22:33:44:55"),
            ("device_mac", "连接设备的MAC地址（患者/医护腕带或设备标签）", "AA:BB:CC:DD:EE:FF"),
            ("associate_time", "设备关联AP的时间（上线时间）", "2024-01-15 08:00:00"),
            ("disassociate_time", "设备解除关联AP的时间（下线时间）", "2024-01-15 12:30:00"),
        ]
        for field, desc, example in fields_required:
            st.markdown(f"- **{field}**：{desc}")
            st.markdown(f"  - 示例：`{example}`")

    with col2:
        st.markdown("**可选字段**（有助于更精细分析）")
        fields_optional = [
            ("location", "位置信息（科室、楼层、区域）", "三楼护士站 / ICU-01"),
            ("device_type", "设备类型（患者/医护/其他）", "患者 / 医护"),
        ]
        for field, desc, example in fields_optional:
            st.markdown(f"- **{field}**：{desc}")
            st.markdown(f"  - 示例：`{example}`")

    st.info("💡 如果您的日志中没有 location 或 device_type 字段，系统会使用默认值（'未知'），不影响核心接触网络分析功能。")


def render_field_mapping_guide():
    """渲染字段映射配置方法"""
    st.subheader("🔧 字段映射配置方法")

    st.markdown("""
    如果您的AP日志字段名与标准字段不一致，可以通过**YAML配置文件**进行映射。
    系统启动时会自动检测并应用您配置的映射规则。
    """)

    # YAML配置示例
    default_config = """# AP日志字段映射配置文件
# 将您的原始字段名映射到标准字段名

field_mapping:
  ap_mac:
    - ap_mac           # 您的字段名
    - apmac            # 可能的变体
    - APMAC
    - AP-MAC

  device_mac:
    - device_mac
    - client_mac
    - sta_mac
    - DEVICEMAC

  device_type:
    - device_type
    - user_type
    - device-category

  location:
    - location
    - ssid
    - ap_name
    - APName

  associate_time:
    - associate_time
    - assoc_time
    - start_time

  disassociate_time:
    - disassociate_time
    - disassoc_time
    - end_time

# 缺失字段的默认值
defaults:
  device_type: "未知"

# 日期时间格式（按优先级尝试解析）
datetime_formats:
  - "%Y-%m-%d %H:%M:%S"
  - "%Y-%m-%dT%H:%M:%S"
  - "%Y/%m/%d %H:%M:%S"
"""

    st.markdown("**YAML 配置文件示例**：")
    st.code(default_config, language="yaml")

    # 配置步骤
    st.markdown("**配置步骤**：")
    steps = [
        "1. **创建配置文件**：在项目 `config/` 目录下创建 `field_mapping_custom.yaml`",
        "2. **编辑字段映射**：将您的原始字段名添加到 `field_mapping` 对应的标准字段下",
        "3. **指定日期格式**：如有必要，在 `datetime_formats` 中添加您的日志日期格式",
        "4. **启动时加载**：系统会自动检测 `config/` 目录下的配置文件并应用映射",
    ]
    for step in steps:
        st.markdown(step)

    # 提供配置文件下载
    config_content = yaml.safe_load(default_config)
    yaml_str = yaml.dump(config_content, allow_unicode=True, default_flow_style=False)

    col1, col2 = st.columns([1, 1])
    with col1:
        st.download_button(
            label="📥 下载 field_mapping_custom.yaml",
            data=yaml_str,
            file_name="field_mapping_custom.yaml",
            mime="application/x-yaml",
            help="下载后修改为您实际的字段名",
        )
    with col2:
        st.download_button(
            label="📥 下载默认配置文件",
            data=yaml_str,
            file_name="field_mapping_default.yaml",
            mime="application/x-yaml",
            help="查看系统默认的字段映射配置",
        )


def render_datetime_formats():
    """渲染支持的日期时间格式"""
    st.subheader("📅 支持的日期时间格式")

    st.markdown("系统支持以下日期时间格式，自动解析无需手动指定：")

    formats = [
        ("`YYYY-MM-DD HH:MM:SS`", "2024-01-15 08:30:00", "最常用格式"),
        ("`YYYY-MM-DDTHH:MM:SS`", "2024-01-15T08:30:00", "ISO 8601格式"),
        ("`YYYY-MM-DDTHH:MM:SS.f`", "2024-01-15T08:30:00.123456", "带微秒"),
        ("`YYYY-MM-DDTHH:MM:SS.fZ`", "2024-01-15T08:30:00.123456Z", "UTC格式"),
        ("`YYYY/MM/DD HH:MM:SS`", "2024/01/15 08:30:00", "斜杠分隔"),
        ("`YYYYMMDDHHMMSS`", "20240115083000", "紧凑数字格式"),
        ("`DD/MM/YYYY HH:MM:SS`", "15/01/2024 08:30:00", "英式格式"),
        ("`DD-MM-YYYY HH:MM:SS`", "15-01-2024 08:30:00", "欧式格式"),
    ]

    cols = st.columns(2)
    for idx, (fmt, example, note) in enumerate(formats):
        with cols[idx % 2]:
            st.markdown(f"- {fmt}")
            st.markdown(f"  - 示例：`{example}` （{note}）")


def render_device_type_guide():
    """渲染设备类型标记说明"""
    st.subheader("🏷️ 设备类型标记")

    st.markdown("""
    系统会根据 `device_type` 字段区分**患者**和**医护人员**，
    以便分析患者-医护之间的接触风险。
    """)

    col1, col2 = st.columns(2)

    with col1:
        st.markdown("**标准设备类型值**：")
        type_values = [
            ("患者", "患者腕带、设备等"),
            ("医护", "医生、护士、工作站等"),
            ("未知", "无法确定类型的设备"),
        ]
        for val, desc in type_values:
            st.markdown(f"- `{val}`：{desc}")

    with col2:
        st.markdown("**建议的标记方式**：")
        st.markdown("""
        - 如果日志中有角色/岗位字段，映射到 `device_type`
        - 如果没有明确类型，默认标记为 `未知`，不影响分析
        - 高风险分析会单独统计**患者-医护**接触事件
        """)

    st.warning("""
    ⚠️ **重要提示**：
    - `device_type` 字段**不是**必需字段，缺失时默认值为 `未知`
    - 即使没有设备类型，系统仍能进行完整的接触网络分析
    - 只有在进行「患者-医护接触专项分析」时才需要此字段
    """)


def render_auto_detection():
    """渲染自动检测机制说明"""
    st.subheader("🤖 自动检测机制")

    st.markdown("""
    系统内置**字段自动检测**功能，支持识别以下常见AP日志格式：
    """)

    detection_info = [
        ("Ruijie 锐捷", "apmac, clientmac, location, assoc-time, disassoc-time"),
        ("Huawei 华为", "ap-id, sta-mac, ap-name, assoc-time, last-disassoc-time"),
        ("H3C 华三", "ap-mac, client-mac, ap-name, assocbegin, assocend"),
        ("Aruba", "ap-name, client-mac, ap-group, assoc_time, disassoc_time"),
        ("Generic 通用", "ap_mac, device_mac, location, associate_time, disassociate_time"),
    ]

    for vendor, pattern in detection_info:
        st.markdown(f"- **{vendor}**：自动识别 `{pattern}` 模式")

    st.markdown("""
    **自动检测流程**：
    1. 读取上传文件的CSV表头或JSON键名
    2. 与已知格式模式进行匹配
    3. 匹配成功时自动应用对应映射规则
    4. 匹配失败时使用用户自定义配置文件（如有）
    """)


def render_mock_data_download():
    """渲染Mock数据下载"""
    st.subheader("🧪 获取测试数据")

    st.markdown("如果您没有现成的AP日志数据，可以下载系统生成的Mock数据进行测试：")

    col1, col2 = st.columns([1, 1])

    with col1:
        n_devices = st.number_input(
            "设备数量",
            min_value=10,
            max_value=500,
            value=100,
            help="生成的设备数量",
        )

    with col2:
        n_aps = st.number_input(
            "AP数量",
            min_value=5,
            max_value=50,
            value=10,
            help="生成的AP数量",
        )

    time_range = st.slider(
        "时间跨度（小时）",
        min_value=1,
        max_value=72,
        value=24,
        help="模拟数据的时间跨度",
    )

    if st.button("🎲 生成并下载 Mock CSV 数据", type="primary"):
        with st.spinner("正在生成Mock数据..."):
            df = generate_ap_log(
                n_devices=n_devices,
                n_aps=n_aps,
                time_range_hours=time_range,
                overlap_rate=0.3,
                seed=42,
            )

        csv_data = df.to_csv(index=False)
        st.session_state.mock_csv_data = csv_data

        st.success(f"已生成 {n_devices} 个设备、{n_aps} 个AP、{time_range} 小时的数据！")

    if st.session_state.mock_csv_data is not None:
        st.download_button(
            label="📥 下载已生成的 Mock CSV",
            data=st.session_state.mock_csv_data,
            file_name="sample_ap_log.csv",
            mime="text/csv",
            help="下载之前生成的Mock数据",
        )

    st.info("💡 Mock数据包含患者和医护人员两种设备类型，可用于完整测试患者-医护接触分析功能。")


def render_faq():
    """渲染常见问题"""
    st.subheader("❓ 常见问题")

    qas = [
        ("Q: 我的日志格式不在支持列表中怎么办？",
         "A: 请参考「字段映射配置方法」创建自定义YAML配置文件，将您的字段名映射到标准字段名。"),
        ("Q: 日期时间格式不在支持列表中怎么办？",
         "A: 在YAML配置文件的 `datetime_formats` 中添加您日志的日期格式即可。"),
        ("Q: 缺少 device_type 字段会影响分析吗？",
         "A: 不会影响核心的接触网络分析，但无法进行「患者-医护接触专项分析」。"),
        ("Q: 日志中有多个时区或时间戳不准确怎么办？",
         "A: 建议在预处理阶段统一时区，系统只解析日期时间字符串，不做时区转换。"),
        ("Q: 如何批量处理多个日志文件？",
         "A: 请使用CLI工具的 `analyze` 命令，支持批量指定多个输入文件。详细信息请参考README。"),
    ]

    for q, a in qas:
        with st.expander(q):
            st.markdown(a)


def main():
    """页面入口"""
    render_page_config()
    init_session_state()
    render_header()

    # 页面分区
    render_overview()
    st.divider()

    col1, col2 = st.columns([1, 1])
    with col1:
        render_standard_fields()
    with col2:
        render_device_type_guide()

    st.divider()
    render_auto_detection()
    st.divider()
    render_field_mapping_guide()
    st.divider()
    render_datetime_formats()
    st.divider()
    render_mock_data_download()
    st.divider()
    render_faq()


if __name__ == "__main__":
    main()
