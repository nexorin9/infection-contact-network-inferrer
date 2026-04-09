# Infection-Contact-Network-Inferrer（院感接触网络重建工具）

## 项目简介

院感接触网络重建工具——基于Wi-Fi AP认证日志，自动重建患者与医护人员之间的时空接触网络，输出高风险接触对清单，用于院感溯源调查。

## 核心功能

- **数据解析**：支持CSV/JSON格式的AP日志，自动识别Ruijie/Huawei/H3C等主流厂商格式
- **接触检测**：基于"同一AP下共现超过30分钟"规则，检测设备间接触事件
- **网络构建**：用NetworkX构建无向加权接触网络，支持邻接矩阵导出
- **风险评估**：支持多维度阈值配置（累计时长/接触次数/单次时长），自动标记高风险接触对
- **报告生成**：支持CSV、JSON、HTML多格式报告导出
- **可视化**：Streamlit交互式仪表盘，支持网络图、时间范围筛选、患者-医护接触统计

## 技术架构

```
数据加载 → 字段映射 → 接触网络构建 → 高风险检测 → 报告生成
                              ↓
                         CLI / Streamlit 仪表盘
```

- Python 3.10+
- NetworkX（网络分析）
- Pandas（数据处理）
- Streamlit + Plotly（可视化）
- 纯图论算法，弱LLM（仅报告措辞边缘）

## 安装

```bash
pip install -r requirements.txt
```

## 示例输出截图

### 主页仪表盘
![主页截图](tests/screenshots/home.png)

### 网络可视化
![网络截图](tests/screenshots/network.png)

### 风险分析
![风险分析截图](tests/screenshots/risk.png)

## 快速体验

项目已提供示例数据，可直接体验分析流程：

```bash
# 使用示例数据（100设备、10AP、24小时）进行分析
python -m src.cli analyze --input data/sample_ap_log.csv --output data/output --html
```

或启动 Streamlit 仪表盘，在首页上传 `data/sample_ap_log.csv` 或点击「生成示例数据」按钮快速体验。

## 快速开始

### CLI 批量分析

```bash
# 生成模拟AP日志
python -m src.mock_ap_log_generator --n-devices 100 --n-aps 10 --output data/sample.csv

# 分析AP日志
python -m src.cli analyze --input data/sample.csv --output report/

# 查询单设备接触网络
python -m src.cli query-device --input data/sample.csv --device "XX:XX:XX:XX:XX:XX"

# 导出报告
python -m src.cli export-report --input data/sample.csv --format html --output report.html
```

### Streamlit 可视化仪表盘

```bash
cd infection-contact-network-inferrer
streamlit run streamlit_app/main.py
```

然后在浏览器中打开 http://localhost:8501

## 数据格式

### 输入：AP日志CSV

| 字段 | 说明 |
|------|------|
| ap_mac | AP设备MAC地址 |
| device_mac | 连接设备MAC地址 |
| location | 位置/科室 |
| associate_time | 关联时间（ISO格式） |
| disassociate_time | 断联时间（ISO格式） |

### 字段映射配置

不同厂商AP日志可通过YAML配置文件自定义字段映射，详见 `config/field_mapping_default.yaml`

支持的厂商格式：
- Ruijie（锐捷）
- Huawei（华为）
- H3C（华三）
- Aruba
- 通用CSV格式

详细适配说明请参考 Streamlit 仪表盘中的「格式说明」页面。

## 使用场景

- 院内感染（ICU、新生儿、手术室）溯源调查
- 传染病接触链分析
- 医院感染暴发应急响应

## 项目结构

```
infection-contact-network-inferrer/
├── README.md
├── requirements.txt
├── package.json          # Node.js 备用工具链
├── .gitignore
├── buymeacoffee.png      # 打赏二维码
├── src/
│   ├── mock_ap_log_generator.py  # Mock数据生成
│   ├── ap_log_parser.py          # 日志解析
│   ├── field_mapper.py           # 字段映射
│   ├── contact_engine.py         # 接触检测
│   ├── contact_network_builder.py # 网络构建
│   ├── risk_detector.py          # 风险检测
│   ├── report_generator.py       # 报告生成
│   └── cli.py                    # CLI入口
├── streamlit_app/
│   ├── main.py              # 主入口
│   ├── home.py              # 主页
│   ├── network_view.py      # 网络可视化
│   ├── risk_analysis.py     # 风险分析
│   ├── device_query.py      # 设备查询
│   ├── export.py            # 报告导出
│   └── format_guide.py      # 格式说明
├── config/
│   └── field_mapping_default.yaml  # 默认字段映射
├── data/
│   └── sample_ap_log.csv    # 示例数据
└── tests/
    └── ...
```

## 免责声明

本工具仅供院感溯源调查辅助使用，最终判断需结合流行病学调查和临床信息综合评估。

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
