from __future__ import annotations
from cook_data_core.devices import display_name
from typing import Any
from .contracts.devices import validate_btbu_execution, validate_midea_workflow, validate_openfire_execution

def edit_device(payload: dict[str, Any], selector: dict[str, Any], changes: dict[str, Any]) -> None:
    body = payload.get("payload", payload)
    calls = body.get("execution", {}).get("calls") if isinstance(body.get("execution"), dict) else None
    index = selector.get("index")
    if calls is not None:
        if not isinstance(index, int) or index < 0 or index >= len(calls):
            raise ValueError("device call step not found")
        value = changes.get("value")
        if not isinstance(value, str):
            raise ValueError(display_name("btbu_robot") + " 调用必须为字符串")
        calls[index] = value
        if payload.get("device_id") in {"btbu", "btbu_robot"}:
            validate_btbu_execution(body)
        return
    workflow = body.get("cooking_workflow")
    if not isinstance(workflow, list) or not isinstance(index, int) or not 0 <= index < len(workflow):
        raise ValueError("device workflow step not found")
    value = changes.get("value")
    if not isinstance(value, dict) or set(value) - {"instruction", "action", "mode", "temperature_c", "duration_seconds", "parameters"}:
        raise ValueError("unsupported device field")
    step = workflow[index]
    if not isinstance(step, dict): raise ValueError("device step is not structured")
    for key, val in value.items():
        if key in {"temperature_c", "duration_seconds"} and (not isinstance(val, (int, float)) or val < 0):
            raise ValueError(f"invalid {key}")
        if key in {"instruction", "action", "mode"} and not isinstance(val, str): raise ValueError(f"invalid {key}")
        step[key] = val
    device = payload.get("device_id") or body.get("device_type")
    if device in {"midea", "midea_steam_roast"}:
        if body.get("device_type") == "steam_roast":
            body = dict(body); body["device_type"] = "midea"
        for step in body.get("cooking_workflow", []):
            if isinstance(step.get("parameters"), dict):
                step["parameters"] = {k: v for k, v in step["parameters"].items() if v is not None}
        validate_midea_workflow(body)
    elif device in {"openfire", "openfire_household"}: validate_openfire_execution(body)
