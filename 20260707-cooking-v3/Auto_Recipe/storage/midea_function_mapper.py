"""Map structured recipe steps to a reviewable Midea steam-roast workflow."""
from __future__ import annotations

import json
import re
from typing import Any

PREHEAT_KEYWORDS = ("预热", "加热至", "烤箱预热", "设备预热")
COOK_KEYWORDS = ("蒸", "烤", "烹饪", "加热", "焖", "煮", "炖", "烘")
OPERATOR_KEYWORDS = ("取出", "放入", "打开", "关闭", "检查", "翻面", "搅拌", "装盘", "盛出")
MODE_KEYWORDS = {
    "steam_roast": ("蒸烤", "先蒸后烤"),
    "steam": ("蒸汽", "清蒸", "蒸"),
    "roast": ("烤", "烘烤", "烘焙"),
    "grill": ("烧烤", "炙烤"),
}


def _text(step: dict[str, Any]) -> str:
    actions = step.get("actions", [])
    if not isinstance(actions, list):
        actions = []
    return " ".join([str(step.get("name", "")), *(str(action) for action in actions)]).strip()


def _temperature(text: str) -> int | None:
    match = re.search(r"(\d+)\s*(?:℃|°\s*C|度|摄氏度)", text, re.IGNORECASE)
    return int(match.group(1)) if match else None


def _duration(text: str) -> int | None:
    total = 0
    for match in re.finditer(r"(\d+(?:\.\d+)?)\s*(分钟|分|min(?:ute)?s?)", text, re.IGNORECASE):
        total += int(float(match.group(1)) * 60)
    for match in re.finditer(r"(\d+(?:\.\d+)?)\s*(秒|s(?:ec(?:ond)?s?)?)\b", text, re.IGNORECASE):
        total += int(float(match.group(1)))
    return total or None


def _mode(text: str) -> str | None:
    return next((mode for mode, words in MODE_KEYWORDS.items() if any(word in text for word in words)), None)


def _steps(final_json: dict[str, Any]):
    dish = final_json.get("dish") or {}
    dish_id = str(dish.get("dish_id", "unknown"))
    phases = sorted(final_json.get("phases", []), key=lambda phase: phase.get("ord", 0))
    abstracts = final_json.get("abstracts", {})
    step_groups = final_json.get("steps", {})
    counter = 0
    workflow: list[dict[str, Any]] = []
    warnings: list[str] = []
    for phase in phases:
        phase_ord = str(phase.get("ord", ""))
        for abstract_index, abstract in enumerate(abstracts.get(phase_ord, [])):
            abstract_id = f"{dish_id}_ph{phase_ord}_ab{abstract_index}"
            for step in step_groups.get(abstract_id, []):
                text = _text(step)
                if not text:
                    continue
                counter += 1
                action = "PREHEAT" if any(word in text for word in PREHEAT_KEYWORDS) else (
                    "OPERATOR_CONFIRM" if any(word in text for word in OPERATOR_KEYWORDS) else (
                        "COOK" if any(word in text for word in COOK_KEYWORDS) else "OPERATOR_CONFIRM"
                    )
                )
                executor = "HUMAN" if action == "OPERATOR_CONFIRM" else "DEVICE"
                mode, temperature, duration = _mode(text), _temperature(text), _duration(text)
                requires_confirmation = executor == "HUMAN" or (action == "COOK" and duration is None)
                step_id = f"S{phase_ord}.{counter}"
                workflow.append({
                    "step_id": step_id,
                    "action": action,
                    "executor": executor,
                    "instruction": text,
                    "parameters": {
                        "mode": mode,
                        "temperature_c": temperature,
                        "duration_seconds": duration,
                        "note": f"来自{phase.get('name', '阶段')}/{abstract.get('name', '步骤')}",
                    },
                    "requires_confirmation": requires_confirmation,
                    "preconditions": [],
                    "completion_condition": "",
                    "source_step_numbers": [counter],
                })
                if action == "COOK" and not mode:
                    warnings.append(f"[{step_id}] 未能识别烹饪模式，请人工核对")
                if action in {"COOK", "PREHEAT"} and not temperature:
                    warnings.append(f"[{step_id}] 缺少温度参数，请人工核对")
    if not workflow:
        warnings.append("未能从结构化菜谱中提取有效的烹饪步骤")
    return workflow, warnings


def build_midea_workflow(final_json: dict[str, Any]) -> dict[str, Any]:
    workflow, warnings = _steps(final_json)
    dish = final_json.get("dish") or {}
    return {
        "recipe_name": dish.get("name", "未命名菜谱"),
        "device_type": "steam_roast",
        "cooking_workflow": workflow,
        "warnings": warnings,
    }


def generate_midea_json_text(workflow_data: dict[str, Any]) -> str:
    return json.dumps({
        "recipe_name": workflow_data["recipe_name"],
        "device_type": "steam_roast",
        "schema_version": "1.0",
        "cooking_workflow": workflow_data["cooking_workflow"],
    }, ensure_ascii=False, indent=2)
