"""
Mock AP Log Generator - 生成模拟Wi-Fi AP认证日志

用于测试和演示院感接触网络重建工具。支持配置设备数量、AP数量、
时间范围和重叠率，生成符合规范格式的AP日志数据。
"""

import random
from datetime import datetime, timedelta
from typing import Optional

import pandas as pd


# 医院常见科室列表
HOSPITAL_LOCATIONS = [
    "ICU-1床区",
    "ICU-2床区",
    "新生儿科-1区",
    "新生儿科-2区",
    "手术室-A区",
    "手术室-B区",
    "心内科-3楼",
    "呼吸科-4楼",
    "感染科-5楼",
    "神经内科-6楼",
    "急诊科-1楼",
    "放射科-2楼",
    "检验科-1楼",
    "血透室-3楼",
    "肿瘤科-7楼",
]


def generate_mac(prefix: str = "XX") -> str:
    """生成随机MAC地址

    Args:
        prefix: MAC前缀，默认使用XX占位，实际生成时替换为随机两位十六进制数

    Returns:
        格式为 XX:XX:XX:XX:XX:XX 的MAC地址字符串
    """
    octets = [random.randint(0, 255) for _ in range(6)]
    return ":".join(f"{o:02X}" for o in octets)


def generate_ap_macs(n_aps: int) -> list[str]:
    """生成指定数量的AP MAC地址

    Args:
        n_aps: AP数量

    Returns:
        AP MAC地址列表
    """
    return [generate_mac() for _ in range(n_aps)]


def generate_device_macs(n_devices: int) -> list[str]:
    """生成指定数量的设备MAC地址

    Args:
        n_devices: 设备数量

    Returns:
        设备MAC地址列表
    """
    return [generate_mac() for _ in range(n_devices)]


def generate_time_windows(
    start_time: datetime,
    end_time: datetime,
    overlap_rate: float,
    seed: Optional[int] = None,
) -> list[tuple[datetime, datetime]]:
    """生成时间窗口列表，确保指定比例的时间窗口存在重叠

    Args:
        start_time: 时间范围开始
        end_time: 时间范围结束
        overlap_rate: 重叠率（0.0-1.0），表示希望有多少比例的设备对存在时间重叠
        seed: 随机种子，用于复现

    Returns:
        (关联时间, 断联时间) 元组列表
    """
    if seed is not None:
        random.seed(seed)

    total_seconds = (end_time - start_time).total_seconds()
    if total_seconds <= 0:
        raise ValueError("end_time must be after start_time")

    # 将时间范围分成多个时段
    n_windows = max(10, int(overlap_rate * 100))
    period_length = total_seconds / n_windows

    windows = []
    for i in range(n_windows):
        period_start = start_time + timedelta(seconds=i * period_length)
        # 每个时段内生成一个随机长度的连接
        duration_hours = random.uniform(0.5, 4.0)
        duration_seconds = duration_hours * 3600

        # 确保不超出总时间范围
        window_end = min(
            period_start + timedelta(seconds=duration_seconds),
            end_time,
        )
        if window_end > period_start + timedelta(minutes=5):
            windows.append((period_start, window_end))

    return windows


def generate_ap_log(
    n_devices: int = 100,
    n_aps: int = 10,
    time_range_hours: int = 24,
    overlap_rate: float = 0.3,
    start_time: Optional[datetime] = None,
    seed: Optional[int] = None,
) -> pd.DataFrame:
    """生成模拟AP日志数据

    Args:
        n_devices: 设备数量（默认100）
        n_aps: AP数量（默认10）
        time_range_hours: 时间跨度（小时，默认24）
        overlap_rate: 设备间重叠率（0.0-1.0，默认0.3）
            - 表示当两个设备在同一个AP下时，有30%的概率时间窗口存在重叠
            - 这会影响到最终生成的接触事件数量
        start_time: 日志开始时间（默认当前时间的0点）
        seed: 随机种子，用于复现相同数据

    Returns:
        DataFrame，包含以下列：
        - ap_mac: AP设备MAC地址
        - device_mac: 连接设备MAC地址
        - location: 位置/科室
        - associate_time: 关联时间（ISO格式字符串）
        - disassociate_time: 断联时间（ISO格式字符串）

    Raises:
        ValueError: 当参数无效时抛出

    Example:
        >>> df = generate_ap_log(n_devices=50, n_aps=5, overlap_rate=0.5)
        >>> df.head()
          ap_mac                          device_mac   location      associate_time      disassociate_time
        0  AA:BB:CC:DD:EE:FF  11:22:33:44:55:66    ICU-1床区    2024-01-01T08:00:00  2024-01-01T12:30:00
    """
    if seed is not None:
        random.seed(seed)

    if n_devices <= 0:
        raise ValueError("n_devices must be positive")
    if n_aps <= 0:
        raise ValueError("n_aps must be positive")
    if time_range_hours <= 0:
        raise ValueError("time_range_hours must be positive")
    if not 0.0 <= overlap_rate <= 1.0:
        raise ValueError("overlap_rate must be between 0.0 and 1.0")

    # 设置时间范围
    if start_time is None:
        start_time = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    end_time = start_time + timedelta(hours=time_range_hours)

    # 生成AP和设备MAC列表
    ap_macs = generate_ap_macs(n_aps)
    device_macs = generate_device_macs(n_devices)

    # 设备类型标记（患者vs医护人员），用于后续风险分析
    # 前30%为患者，后70%为医护人员
    patient_count = int(n_devices * 0.3)
    device_types = ["患者"] * patient_count + ["医护"] * (n_devices - patient_count)
    random.shuffle(device_types)

    # 为每个设备分配位置和AP
    # 每个设备会连接到1-3个不同的AP
    records = []
    total_seconds = (end_time - start_time).total_seconds()

    for i, device_mac in enumerate(device_macs):
        device_type = device_types[i]
        # 每个设备连接1-3个AP
        n_connections = random.randint(1, min(3, n_aps))
        connected_aps = random.sample(ap_macs, n_connections)

        for ap_mac in connected_aps:
            location = random.choice(HOSPITAL_LOCATIONS)

            # 生成连接时间
            # 重叠率影响：同一AP下的设备是否有重叠的时间窗口
            if random.random() < overlap_rate:
                # 有重叠的时间窗口 - 在时间范围内随机选一个起点
                offset_seconds = random.uniform(0, total_seconds * 0.8)
                connection_start = start_time + timedelta(seconds=offset_seconds)
            else:
                # 无重叠的时间窗口 - 分布在不同时间段
                offset_seconds = random.uniform(0, total_seconds * 0.5)
                connection_start = start_time + timedelta(seconds=offset_seconds)

            # 连接时长0.5-4小时
            duration_hours = random.uniform(0.5, 4.0)
            connection_end = min(
                connection_start + timedelta(hours=duration_hours),
                end_time,
            )

            # 确保最小连接时间
            if (connection_end - connection_start).total_seconds() < 300:  # 5分钟
                connection_end = connection_start + timedelta(minutes=30)

            records.append(
                {
                    "ap_mac": ap_mac,
                    "device_mac": device_mac,
                    "device_type": device_type,
                    "location": location,
                    "associate_time": connection_start.isoformat(),
                    "disassociate_time": connection_end.isoformat(),
                }
            )

    df = pd.DataFrame(records)

    # 按时间和设备排序
    df = df.sort_values(["device_mac", "associate_time"]).reset_index(drop=True)

    return df


def save_to_csv(df: pd.DataFrame, filepath: str) -> None:
    """保存DataFrame到CSV文件

    Args:
        df: AP日志DataFrame
        filepath: 输出文件路径
    """
    df.to_csv(filepath, index=False)


def main():
    """命令行入口，生成示例AP日志"""
    import argparse

    parser = argparse.ArgumentParser(description="生成模拟AP日志")
    parser.add_argument(
        "--n-devices",
        type=int,
        default=100,
        help="设备数量（默认100）",
    )
    parser.add_argument(
        "--n-aps",
        type=int,
        default=10,
        help="AP数量（默认10）",
    )
    parser.add_argument(
        "--time-range-hours",
        type=int,
        default=24,
        help="时间跨度小时数（默认24）",
    )
    parser.add_argument(
        "--overlap-rate",
        type=float,
        default=0.3,
        help="设备间重叠率0.0-1.0（默认0.3）",
    )
    parser.add_argument(
        "--output",
        type=str,
        default="data/sample_ap_log.csv",
        help="输出CSV文件路径",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="随机种子（默认42）",
    )

    args = parser.parse_args()

    print(
        f"生成模拟AP日志: {args.n_devices}设备, {args.n_aps}AP, "
        f"{args.time_range_hours}小时, 重叠率{args.overlap_rate}"
    )

    df = generate_ap_log(
        n_devices=args.n_devices,
        n_aps=args.n_aps,
        time_range_hours=args.time_range_hours,
        overlap_rate=args.overlap_rate,
        seed=args.seed,
    )

    # 确保输出目录存在
    import os

    output_dir = os.path.dirname(args.output)
    if output_dir:
        os.makedirs(output_dir, exist_ok=True)

    save_to_csv(df, args.output)
    print(f"已保存到: {args.output}")
    print(f"共 {len(df)} 条记录")


if __name__ == "__main__":
    main()
