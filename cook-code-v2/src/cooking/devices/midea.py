"""Translate standard-process leaf nodes into the existing Midea workflow shape."""
from __future__ import annotations

from typing import Any
from .schemas import validate_midea_workflow

from .midea_rules import (
    COOK_KEYWORDS,
    MODE_KEYWORDS,
    OPERATOR_KEYWORDS,
    PREHEAT_KEYWORDS,
    _duration,
    _mode,
    _temperature,
)


def _walk_leaves(node: dict[str, Any], stage_name: str = "", abstract_name: str = ""):
    if node.get("kind") == "stage":
        stage_name = str(node.get("name", ""))
    elif node.get("kind") == "abstract":
        abstract_name = str(node.get("name", ""))
    if node.get("kind") == "leaf":
        yield node, stage_name, abstract_name
    for child in node.get("children", []):
        yield from _walk_leaves(child, stage_name, abstract_name)


def translate(standard_process: dict[str, Any], *, spec: dict | None = None) -> dict[str, Any]:
    workflow: list[dict[str, Any]] = []
    warnings: list[str] = []
    for counter, (leaf, stage_name, abstract_name) in enumerate(
        _walk_leaves(standard_process["root_function"]), start=1
    ):
        params = dict(leaf.get("params") or {})
        actions = params.get("actions", [])
        text = " ".join([str(leaf.get("name", params.get("name", ""))), *(str(action) for action in actions)]).strip()
        if not text:
            continue
        action = "PREHEAT" if any(word in text for word in PREHEAT_KEYWORDS) else (
            "OPERATOR_CONFIRM" if any(word in text for word in OPERATOR_KEYWORDS) else (
                "COOK" if any(word in text for word in COOK_KEYWORDS) else "OPERATOR_CONFIRM"
            )
        )
        executor = "HUMAN" if action == "OPERATOR_CONFIRM" else "DEVICE"
        mode, temperature, duration = _mode(text), _temperature(text), _duration(text)
        step_id = f"S{counter}"
        workflow.append({
            "step_id": step_id,
            "action": action,
            "executor": executor,
            "instruction": text,
            "parameters": {
                "mode": mode,
                "temperature_c": temperature,
                "duration_seconds": duration,
                "note": f"来自{stage_name}/{abstract_name}",
            },
            "requires_confirmation": executor == "HUMAN" or (action == "COOK" and duration is None),
            "preconditions": [],
            "completion_condition": "",
            "source_step_numbers": [counter],
            "source_function_id": leaf["function_id"],
        })
        if action == "COOK" and not mode:
            warnings.append(f"[{step_id}] 未能识别烹饪模式，请人工核对")
        if action in {"COOK", "PREHEAT"} and not temperature:
            warnings.append(f"[{step_id}] 缺少温度参数，请人工核对")
    if not workflow:
        warnings.append("未能从标准工艺函数树中提取有效的烹饪步骤")
    result = {
        "recipe_name": standard_process.get("recipe_name", "未命名菜谱"),
        "device_type": "midea",
        "schema_version": "1.0",
        "cooking_workflow": workflow,
        "warnings": warnings,
    }
    # The copied schema permits an absent mode, but not null. Never invent a mode.
    for step in workflow:
        if step['parameters']['mode'] is None:
            del step['parameters']['mode']
    validate_midea_workflow(result)
    return result
