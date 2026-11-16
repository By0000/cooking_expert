"""
将调度方案转换为可执行序列

读取 sched_dag_v1.json 和 schedule_exec_v1.json，
生成 Python 风格的序列表示文本。

函数签名参考 function_define.txt:
- wash(food)
- cut(food, appr, size=None)
- heat(tool, temp)
- add(tool, item, q=None)
- pour(item, tool)
- process(tool, op, dur=None, temp=None, u=None)
- mix(tool, u=None)
- crack(food, tool)
- serve(tool)
- *parallel(T)
- *sequence(T)
"""

import json
from pathlib import Path
from typing import Any, Dict, List


def load_json(path: str | Path) -> Dict[str, Any]:
    """加载 JSON 文件"""
    with open(path, 'r', encoding='utf-8') as f:
        return json.load(f)


# ── 动作名 → 函数类别映射 ──────────────────────────────────
ACTION_CATEGORIES: Dict[str, str] = {}
_CATEGORIES = {
    "wash": ["洗净", "清洗", "洗", "冲洗", "淘洗", "漂洗"],
    "cut": ["切丝", "切片", "切块", "切丁", "切段", "切末", "切碎", "切条",
            "斜切", "改刀", "剁碎", "剁", "拍碎", "拍破"],
    "heat": ["加热", "热锅", "热油", "烧油", "烧锅", "预热"],
    "add": ["加入", "放入", "下", "添", "投入"],
    "pour": ["倒入", "淋入", "浇入"],
    "process": ["翻炒", "炒", "爆炒", "煸炒", "滑炒", "干炒", "清炒", "爆",
                "爆香", "煎", "炸", "蒸", "煮", "炖", "焖", "烤", "烧制",
                "红烧", "干煸", "卤", "焯水", "过油", "收汁", "熬",
                "微波", "烤制", "复炸"],
    "mix": ["拌匀", "搅拌", "混合", "打散", "抓匀", "搅散", "调和", "搅打"],
    "serve": ["出锅", "装盘", "盛出", "上碟", "摆盘", "装碗"],
    "crack": ["打", "敲"],
    "marinate": ["腌制", "腌", "腌渍", "码味"],
}
for _cat, _names in _CATEGORIES.items():
    for _n in _names:
        ACTION_CATEGORIES[_n] = _cat

# 容器类工具优先级
CONTAINER_TOOLS = ["锅", "炒锅", "平底锅", "砂锅", "蒸锅", "高压锅", "盆", "碗", "盘", "砧板"]


def _categorize_action(name: str) -> str:
    """将动作名映射到函数类别"""
    if name in ACTION_CATEGORIES:
        return ACTION_CATEGORIES[name]
    # 关键字匹配
    for keyword in ["切", "剁", "拍"]:
        if keyword in name:
            return "cut"
    for keyword in ["炒", "煎", "炸", "煮", "炖", "焖", "蒸", "烤", "烧"]:
        if keyword in name:
            return "process"
    if "洗" in name:
        return "wash"
    if "腌" in name:
        return "marinate"
    if "拌" in name or "搅" in name:
        return "mix"
    if "出" in name or "装" in name or "盛" in name:
        return "serve"
    if "倒" in name or "淋" in name:
        return "pour"
    # 默认归为 process
    return "process"


def _get_container_tool(req: Dict[str, int]) -> str | None:
    """从 req 中获取主要容器工具"""
    for c in CONTAINER_TOOLS:
        if c in req:
            return c
    if req:
        return next(iter(req))
    return None


def _get_item_from_args(args: Dict[str, Any]) -> str:
    """从 args 中提取操作对象名称"""
    if "state" in args:
        return args["state"]
    elif "food" in args:
        food = args["food"]
        return food.get("name", "")
    elif "cond" in args:
        cond = args["cond"]
        return cond.get("name", "")
    return ""


def _get_quant_from_args(args: Dict[str, Any]) -> str:
    """从 args 中提取数量"""
    if "food" in args and "quant" in args["food"]:
        return args["food"]["quant"]
    if "cond" in args and "quant" in args["cond"]:
        return args["cond"]["quant"]
    return ""


def _extract_appr_from_name(name: str) -> str:
    """从切配动作名中提取外观（丝/片/块/丁/段/末/条/碎）"""
    for appr in ["丝", "片", "块", "丁", "段", "末", "条", "碎"]:
        if appr in name:
            return appr
    return ""


def format_function_call(action: Dict[str, Any]) -> str:
    """
    将动作节点格式化为函数调用字符串。

    根据 function_define.txt 中的函数签名生成调用。
    """
    name = action["name"]
    args = action.get("args", {})
    req = action.get("req", {})
    category = _categorize_action(name)

    if category == "wash":
        food = _get_item_from_args(args)
        return f'wash("{food}")'

    elif category == "cut":
        food = _get_item_from_args(args)
        appr = _extract_appr_from_name(name)
        return f'cut("{food}", "{appr}")'

    elif category == "heat":
        tool = _get_container_tool(req) or "锅"
        temp = args.get("temperature", "")
        if temp:
            return f'heat("{tool}", "{temp}")'
        return f'heat("{tool}", "中火")'

    elif category == "add":
        tool = _get_container_tool(req) or "锅"
        item = _get_item_from_args(args)
        quant = _get_quant_from_args(args)
        if quant:
            return f'add("{tool}", "{item}", "{quant}")'
        return f'add("{tool}", "{item}")'

    elif category == "pour":
        item = _get_item_from_args(args)
        tool = _get_container_tool(req) or "锅"
        return f'pour("{item}", "{tool}")'

    elif category == "process":
        tool = _get_container_tool(req) or "锅"
        dur = args.get("duration", "")
        temp = args.get("temperature", "")
        parts = [f'"{tool}"', f'"{name}"']
        if dur:
            parts.append(f'"{dur}"')
        if temp:
            parts.append(f'"{temp}"')
        return f'process({", ".join(parts)})'

    elif category == "mix":
        tool = _get_container_tool(req) or "盆"
        return f'mix("{tool}")'

    elif category == "serve":
        tool = _get_container_tool(req) or "锅"
        return f'serve("{tool}")'

    elif category == "marinate":
        tool = _get_container_tool(req) or "盆"
        food = _get_item_from_args(args)
        dur = args.get("duration", "")
        if dur:
            return f'process("{tool}", "{name}", "{dur}")'
        if food:
            return f'add("{tool}", "{food}")'
        return f'mix("{tool}")'

    elif category == "crack":
        food = _get_item_from_args(args)
        tool = _get_container_tool(req) or "碗"
        return f'crack("{food}", "{tool}")'

    else:
        # fallback: 归为 process
        tool = _get_container_tool(req) or "锅"
        dur = args.get("duration", "")
        if dur:
            return f'process("{tool}", "{name}", "{dur}")'
        return f'process("{tool}", "{name}")'


def generate_sequence_text(
    sched_dag: Dict[str, Any],
    schedule_exec: Dict[str, Any]
) -> str:
    """
    生成序列文本

    Args:
        sched_dag: 调度就绪的 DAG 数据
        schedule_exec: 可执行调度方案

    Returns:
        序列文本字符串
    """
    # 构建动作ID到节点的映射
    action_nodes = sched_dag.get("action_nodes", [])
    action_map = {node["id"]: node for node in action_nodes}

    # 获取 blocks
    blocks = schedule_exec.get("execution_plan", {}).get("blocks", [])

    # 生成序列
    sequence_parts = []

    for block in blocks:
        actions = block.get("actions", [])
        if not actions:
            continue

        # 生成并行动作
        parallel_calls = []
        for action_id in actions:
            if action_id not in action_map:
                continue
            action = action_map[action_id]
            call_str = format_function_call(action)
            parallel_calls.append(f"        {call_str}")

        # 生成 parallel 块
        if len(parallel_calls) == 1:
            # 单个动作，不需要 parallel
            sequence_parts.append(f"    {parallel_calls[0].strip()}")
        else:
            # 多个动作，使用 parallel
            sequence_parts.append("    parallel([")
            sequence_parts.append(",\n".join(parallel_calls))
            sequence_parts.append("    ])")

    # 生成最终文本
    lines = []
    lines.append("recipe = sequence([")
    lines.extend(sequence_parts)
    lines.append("])")

    return "\n".join(lines)


def generate_sequence(
    sched_dag_path: str | Path,
    schedule_exec_path: str | Path,
    output_txt_path: str | Path
) -> None:
    """
    主函数：生成序列文本并保存到文件

    Args:
        sched_dag_path: sched_dag JSON 文件路径
        schedule_exec_path: schedule_exec JSON 文件路径
        output_txt_path: 输出文本文件路径
    """
    # 加载 JSON 文件
    sched_dag = load_json(sched_dag_path)
    schedule_exec = load_json(schedule_exec_path)

    # 生成序列文本
    sequence_text = generate_sequence_text(sched_dag, schedule_exec)

    # 写入文件
    output_path = Path(output_txt_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(sequence_text)


if __name__ == "__main__":
    import sys

    if len(sys.argv) != 4:
        sys.exit(1)

    sched_dag_path = sys.argv[1]
    schedule_exec_path = sys.argv[2]
    output_txt_path = sys.argv[3]

    generate_sequence(sched_dag_path, schedule_exec_path, output_txt_path)
