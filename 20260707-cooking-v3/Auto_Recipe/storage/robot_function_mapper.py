"""把结构化菜谱转换为需要人工核对的机械臂候选调用序列。"""
from __future__ import annotations

import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any


FUNCTION_DIR = Path(__file__).resolve().parents[2] / "function"
if str(FUNCTION_DIR) not in sys.path:
    sys.path.insert(0, str(FUNCTION_DIR))

from btbu_robot_device import DEFAULT_CABINET_INGREDIENTS, DEFAULT_WOK_SEASONINGS


DEFAULT_COOK_DURATION_MS = 60000
DEFAULT_WAIT_DURATION_MS = 30000

CABINET_INGREDIENTS = set(DEFAULT_CABINET_INGREDIENTS)
WOK_SEASONINGS = set(DEFAULT_WOK_SEASONINGS)

PLATING_KEYWORDS = ["装盘", "摆盘", "盛盘", "盛出", "出锅"]
CLEANING_KEYWORDS = ["洗锅", "刷锅", "清洗锅"]
STIRFRY_KEYWORDS = ["翻炒", "炒制", "炒香", "爆炒", "爆香", "煸炒", "煸香", "滑炒"]
HEAT_KEYWORDS = ["焖", "煮", "炖", "蒸", "加热", "烧", "炸"]
WAIT_KEYWORDS = ["等待", "静置", "放置", "晾"]
OFF_KEYWORDS = ["关火", "熄火"]
IGNORE_KEYWORDS = ["切丝", "切丁", "切块", "切片", "腌制", "去皮", "洗净", "冲洗", "切"]
DELIVERY_KEYWORDS = ["加入", "倒入", "放入", "加油", "调味", "撒入", "撒上"]
DELIVERY_ACTIONS = {"加入", "倒入", "放入", "加油", "调味", "撒", "撒入", "撒上"}

# 设备端使用固定净菜名称，菜谱中的常见形态需要先归一化。
NAME_ALIASES = {
    "鸡肉": "鸡丁",
    "鸡胸肉": "鸡丁",
    "鸡蛋液": "鸡蛋",
    "蛋液": "鸡蛋",
    "黄瓜": "黄瓜块",
    "黄瓜丁": "黄瓜块",
    "青椒": "青椒片",
    "青椒丝": "青椒片",
    "西红柿": "西红柿块",
    "番茄": "西红柿块",
    "番茄块": "西红柿块",
    "干辣椒": "辣椒段",
    "辣椒": "辣椒段",
    "蒜": "蒜瓣",
    "蒜末": "蒜瓣",
    "姜": "姜片",
    "姜末": "姜片",
    "土豆": "土豆丝",
    "猪肉块": "猪肉快",  # 设备白名单当前使用“猪肉快”。
    "肉丝": "猪肉丝",
    "白糖": "白沙糖",
    "砂糖": "白沙糖",
    "糖": "白沙糖",
}


def _match_any(text: str, keywords: list[str]) -> bool:
    return any(keyword in text for keyword in keywords)


def _step_text(step: dict) -> str:
    name = str(step.get("name", ""))
    actions = " ".join(str(action) for action in step.get("actions", []))
    return f"{name} {actions}"


def _step_label(step: dict, abstract_id: str = "") -> str:
    step_id = str(step.get("step_id", "")).strip() or "未编号步骤"
    return f"{abstract_id}/{step_id}" if abstract_id else step_id


def _duration_ms_from_value(value: Any) -> int | None:
    text = str(value or "").strip().lower()
    if not text:
        return None

    milliseconds = re.search(r"(\d+(?:\.\d+)?)\s*(?:毫秒|ms)\b", text)
    minutes = re.search(r"(\d+(?:\.\d+)?)\s*(?:分钟|分|min(?:ute)?s?)", text)
    seconds = re.search(r"(\d+(?:\.\d+)?)\s*(?:秒|s(?:ec(?:ond)?s?)?)\b", text)
    total_ms = 0.0
    if milliseconds:
        total_ms += float(milliseconds.group(1))
    if minutes:
        total_ms += float(minutes.group(1)) * 60000
    if seconds:
        total_ms += float(seconds.group(1)) * 1000
    return max(0, round(total_ms)) if total_ms else None


def _extract_duration_ms(step: dict, default_ms: int) -> tuple[int, bool]:
    for value in step.get("times", []):
        parsed = _duration_ms_from_value(value)
        if parsed is not None:
            return parsed, False
    parsed = _duration_ms_from_value(step.get("name", ""))
    if parsed is not None:
        return parsed, False
    return default_ms, True


def _power_for_text(text: str, default_power: int) -> int:
    temperature = re.search(r"(\d{2,3})\s*(?:℃|°\s*c|摄氏度)", text.lower())
    if temperature:
        value = int(temperature.group(1))
        if value >= 170:
            return 1800
        if value >= 130:
            return 1500
        return 1200
    if _match_any(text, ["大火", "旺火", "高火", "中高火"]):
        return 1800
    if "中火" in text:
        return 1500
    if _match_any(text, ["小火", "低火", "微火"]):
        return 1200
    return default_power


def _canonical_material(raw_name: str, category: str) -> tuple[str, str] | None:
    name = raw_name.strip()
    canonical = NAME_ALIASES.get(name, name)
    if category == "seasoning" and canonical in WOK_SEASONINGS:
        return canonical, "seasoning"
    if canonical in WOK_SEASONINGS:
        return canonical, "seasoning"
    if canonical in CABINET_INGREDIENTS:
        return canonical, "ingredient"
    return None


def _is_delivery_step(step: dict, text: str) -> bool:
    actions = {str(action).strip() for action in step.get("actions", [])}
    return bool(actions & DELIVERY_ACTIONS) or _match_any(text, DELIVERY_KEYWORDS)


def _material_candidates(step: dict, text: str, recipe_ingredients: list[dict]) -> list[tuple[str, str]]:
    found: list[tuple[int, int, str, str]] = []
    for item in recipe_ingredients:
        name = str(item.get("name", "")).strip()
        position = text.find(name) if name else -1
        if position >= 0:
            found.append((position, -len(name), name, str(item.get("category", "ingredient"))))

    input_state = step.get("input_state") or {}
    input_name = str(input_state.get("name", "")).strip()
    if input_name and (input_name in text or not found):
        found.append((max(text.find(input_name), 0), -len(input_name), input_name,
                      str(input_state.get("category", "ingredient"))))

    result = []
    seen = set()
    for _, _, name, category in sorted(found):
        if name not in seen:
            seen.add(name)
            result.append((name, category))
    return result


def _delivery_lines(
    step: dict,
    text: str,
    recipe_ingredients: list[dict],
    abstract_id: str,
) -> tuple[list[str], list[str]]:
    if not _is_delivery_step(step, text):
        return [], []

    lines = []
    warnings = []
    label = _step_label(step, abstract_id)
    candidates = _material_candidates(step, text, recipe_ingredients)
    if not candidates:
        warning = f"{label}: 识别到投料动作，但没有找到可投放的食材或调料"
        return [f"# 警告: {warning}"], [warning]

    delivered = set()
    for raw_name, category in candidates:
        mapped = _canonical_material(raw_name, category)
        if mapped is None:
            warning = f"{label}: “{raw_name}”不在机械臂白名单，未生成投料调用"
            warnings.append(warning)
            lines.append(f"# 警告: {warning}")
            continue
        canonical, target_type = mapped
        if canonical in delivered:
            continue
        delivered.add(canonical)
        if raw_name != canonical:
            lines.append(f"# 名称映射: {raw_name} -> {canonical}")
        method = "deliver_seasoning" if target_type == "seasoning" else "deliver_ingredient"
        lines.append(f'device.{method}("{canonical}")')
    return lines, warnings


def _map_one_step(
    step: dict,
    recipe_ingredients: list[dict] | None = None,
    abstract_id: str = "",
) -> tuple[list[str], list[str]]:
    text = _step_text(step)
    step_name = str(step.get("name", "")).strip()
    label = _step_label(step, abstract_id)
    lines, warnings = _delivery_lines(step, text, recipe_ingredients or [], abstract_id)

    if _match_any(text, STIRFRY_KEYWORDS):
        duration_ms, used_default = _extract_duration_ms(step, DEFAULT_COOK_DURATION_MS)
        power = _power_for_text(text, 1800)
        lines.append(f"device.cooking(set_power={power}, is_rotate=True)")
        lines.append(f"device.sleep(duration_ms={duration_ms})")
        if used_default:
            warnings.append(f"{label}: 未解析到翻炒时间，使用默认 {DEFAULT_COOK_DURATION_MS}ms")
    elif _match_any(text, HEAT_KEYWORDS):
        duration_ms, used_default = _extract_duration_ms(step, DEFAULT_COOK_DURATION_MS)
        power = _power_for_text(text, 1500)
        lines.append(f"device.cooking(set_power={power}, is_rotate=False)")
        lines.append(f"device.sleep(duration_ms={duration_ms})")
        if used_default:
            warnings.append(f"{label}: 未解析到加热时间，使用默认 {DEFAULT_COOK_DURATION_MS}ms")

    if _match_any(text, WAIT_KEYWORDS):
        duration_ms, used_default = _extract_duration_ms(step, DEFAULT_WAIT_DURATION_MS)
        lines.append(f"device.sleep(duration_ms={duration_ms})")
        if used_default:
            warnings.append(f"{label}: 未解析到等待时间，使用默认 {DEFAULT_WAIT_DURATION_MS}ms")

    if _match_any(text, OFF_KEYWORDS):
        lines.append("device.cooking(set_power=0, is_rotate=False)")
    if _match_any(text, PLATING_KEYWORDS):
        lines.append("device.plating()")
    if _match_any(text, CLEANING_KEYWORDS):
        lines.append("device.cleaning()")

    if lines:
        return lines, warnings
    if _match_any(text, IGNORE_KEYWORDS):
        return [f"# 忽略（预处理步骤，机械臂不涉及）: {step_name}"], warnings
    return [f"# 忽略（未识别动作）: {step_name}"], warnings


def _topological_steps(step_list: list[dict], abstract_id: str, warnings: list[str]) -> list[dict]:
    ids = [str(step.get("step_id", "")).strip() for step in step_list]
    usable_ids = [step_id for step_id in ids if step_id]
    if len(set(usable_ids)) != len(usable_ids):
        warnings.append(f"{abstract_id}: step_id 重复，保留原始步骤顺序")
        return step_list

    by_id = {step_id: step for step_id, step in zip(ids, step_list) if step_id}
    original_index = {step_id: index for index, step_id in enumerate(ids) if step_id}
    indegree = {step_id: 0 for step_id in by_id}
    children = {step_id: [] for step_id in by_id}
    for step_id, step in zip(ids, step_list):
        if not step_id:
            continue
        for dependency in step.get("depends_on", []):
            dependency = str(dependency).strip()
            if dependency == step_id:
                warnings.append(f"{abstract_id}/{step_id}: depends_on 自引用，已忽略")
                continue
            if dependency not in by_id:
                warnings.append(f"{abstract_id}/{step_id}: depends_on={dependency} 不在同一抽象步骤内，无法排序")
                continue
            indegree[step_id] += 1
            children[dependency].append(step_id)

    ready = sorted((step_id for step_id, degree in indegree.items() if degree == 0),
                   key=original_index.get)
    ordered_ids = []
    while ready:
        current = ready.pop(0)
        ordered_ids.append(current)
        for child in sorted(children[current], key=original_index.get):
            indegree[child] -= 1
            if indegree[child] == 0:
                ready.append(child)
                ready.sort(key=original_index.get)

    if len(ordered_ids) != len(by_id):
        warnings.append(f"{abstract_id}: depends_on 存在环，未排序部分保留原始顺序")
        ordered_ids.extend(step_id for step_id in ids if step_id not in ordered_ids)

    ordered = [by_id[step_id] for step_id in ordered_ids]
    ordered.extend(step for step_id, step in zip(ids, step_list) if not step_id)
    return ordered


def build_robot_plan(final_json: dict) -> dict:
    """生成候选调用和需要人工处理的诊断信息。"""
    dish_id = final_json["dish"]["dish_id"]
    phases = sorted(final_json.get("phases", []), key=lambda phase: phase.get("ord", 0))
    abstracts = final_json.get("abstracts", {})
    steps_map = final_json.get("steps", {})
    recipe_ingredients = final_json.get("ingredients", [])
    warnings: list[str] = []
    lines: list[str] = []

    all_step_ids = [
        str(step.get("step_id", "")).strip()
        for steps in steps_map.values()
        for step in steps
        if str(step.get("step_id", "")).strip()
    ]
    duplicate_ids = sorted(step_id for step_id, count in Counter(all_step_ids).items() if count > 1)
    if duplicate_ids:
        warnings.append(
            "step_id 在不同抽象步骤中重复（"
            + "、".join(duplicate_ids)
            + "），只能在每个抽象步骤内部处理 depends_on"
        )

    for phase in phases:
        ord_ = phase.get("ord", 0)
        ab_list = abstracts.get(str(ord_), abstracts.get(ord_, []))
        lines.append(f"# ---- 阶段: {phase.get('name', '')} ----")
        for index, abstract in enumerate(ab_list):
            abstract_id = f"{dish_id}_ph{ord_}_ab{index}"
            step_list = _topological_steps(steps_map.get(abstract_id, []), abstract_id, warnings)
            lines.append(f"# 抽象步骤: {abstract.get('name', '')}")
            for step in step_list:
                lines.append(f"# 步骤 {step.get('step_id', '未编号')}: {step.get('name', '')}")
                mapped_lines, step_warnings = _map_one_step(step, recipe_ingredients, abstract_id)
                lines.extend(mapped_lines)
                warnings.extend(step_warnings)

    return {"calls": lines, "warnings": list(dict.fromkeys(warnings))}


def build_robot_calls(final_json: dict) -> list[str]:
    return build_robot_plan(final_json)["calls"]


def build_robot_calls_text(final_json: dict) -> str:
    return "\n".join(build_robot_calls(final_json))


if __name__ == "__main__":
    import json

    if len(sys.argv) != 2:
        print("用法: python storage/robot_function_mapper.py <final_json路径>")
        sys.exit(1)
    data = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    plan = build_robot_plan(data)
    print("\n".join(plan["calls"]))
    if plan["warnings"]:
        print("\n# ---- 人工核对警告 ----")
        for warning in plan["warnings"]:
            print(f"# - {warning}")
