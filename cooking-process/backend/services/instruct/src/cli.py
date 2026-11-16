"""
命令行接口模块

提供食谱数据预处理和任务调度的命令行工具。
"""

import argparse
import json
import re

from data.preprocess import preprocess_raw_dag
from src.io_utils import load_json, save_json
from src.scheduler import schedule_dag, compute_schedule_stats


def parse_json_arg(json_str: str | None) -> dict | None:
    """
    解析命令行中的 JSON 参数，处理各种转义问题

    Args:
        json_str: JSON 字符串（可能包含转义字符）

    Returns:
        解析后的字典，如果输入为空则返回 None

    Raises:
        ValueError: 如果 JSON 解析失败
    """
    if not json_str or json_str.strip() == "":
        return None

    # 尝试直接解析
    try:
        return json.loads(json_str)
    except json.JSONDecodeError:
        pass

    # 尝试去除外层单引号后解析（PowerShell 常见情况）
    if json_str.startswith("'") and json_str.endswith("'"):
        try:
            return json.loads(json_str[1:-1])
        except json.JSONDecodeError:
            pass

    # 尝试去除转义字符
    cleaned = json_str.replace('\\"', '"').replace("\\'", "'")
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        pass

    # 如果都失败了，提供友好的错误提示
    raise ValueError(
        f"无法解析 JSON 参数: {json_str}\n"
        f"请确保使用正确的格式。PowerShell 示例:\n"
        f'  --K \'{{"锅": 1, "铲子": 1}}\'\n'
        f'或者不使用 --K 参数（将使用默认值）'
    )


def cmd_preprocess(args) -> None:
    """
    预处理命令：将 raw_dag_v1 转换为 sched_dag_v1

    Args:
        args: 命令行参数，包含 input 和 output 路径
    """
    raw = load_json(args.input)
    processed = preprocess_raw_dag(raw)
    save_json(processed, args.output, inline_fields={"action_nodes", "deps"})
    print(f"预处理完成: {args.input} -> {args.output}")


def cmd_schedule(args) -> None:
    """
    调度命令：将 sched_dag_v1 转换为 schedule_exec_v1

    Args:
        args: 命令行参数，包含 input、output、M（执行机构约束）和 K（工具约束）
    """
    sched_dag = load_json(args.input)

    # 解析工具约束 K
    try:
        K = parse_json_arg(args.K)
        if K is None:
            # 使用默认工具约束
            K = {"锅": 1, "铲子": 1, "刀": 1, "砧板": 1, "盆": 1}
            print(f"使用默认工具约束: {K}")
    except ValueError as e:
        print(f"错误: {e}")
        return

    # 执行调度
    schedule = schedule_dag(sched_dag, M=args.M, K=K)

    # 保存结果
    save_json(schedule, args.output)
    print(f"调度完成: {args.input} -> {args.output}")

    # 打印统计信息
    stats = compute_schedule_stats(schedule)
    print(f"\n调度统计:")
    print(f"  总 Block 数量: {stats['total_blocks']}")
    print(f"  总动作数量: {stats['total_actions']}")
    print(f"  每个 Block 的动作数: {stats['actions_per_block']}")
    print(f"  最大并行度: {stats['max_parallelism']}")


def main() -> None:
    """主函数：解析命令行参数并执行相应命令"""
    parser = argparse.ArgumentParser(description="Cooking DAG preprocessing and scheduling tools")
    subparsers = parser.add_subparsers(dest="command", required=True, help="可用命令")

    # 预处理命令
    preprocess_parser = subparsers.add_parser("preprocess", help="将 raw_dag_v1 转换为 sched_dag_v1")
    preprocess_parser.add_argument("--input", required=True, help="输入文件路径 (raw_dag_v1.json)")
    preprocess_parser.add_argument("--output", required=True, help="输出文件路径 (sched_dag_v1.json)")

    # 调度命令
    schedule_parser = subparsers.add_parser("schedule", help="将 sched_dag_v1 转换为 schedule_exec_v1")
    schedule_parser.add_argument("--input", required=True, help="输入文件路径 (sched_dag_v1.json)")
    schedule_parser.add_argument("--output", required=True, help="输出文件路径 (schedule_exec_v1.json)")
    schedule_parser.add_argument(
        "--M",
        type=int,
        default=3,
        help="执行机构资源约束：每个 block 内最多可并行执行的动作数量（默认: 3）"
    )
    schedule_parser.add_argument(
        "--K",
        type=str,
        default=None,
        help='工具资源约束：JSON 格式的工具容量上限，如 \'{"锅": 1, "铲子": 1, "刀": 1, "砧板": 1, "盆": 1}\''
    )

    args = parser.parse_args()

    # 执行相应命令
    if args.command == "preprocess":
        cmd_preprocess(args)
    elif args.command == "schedule":
        cmd_schedule(args)


if __name__ == "__main__":
    main()
