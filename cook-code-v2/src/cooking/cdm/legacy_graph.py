"""The legacy final_json export contract, independent of semantic projections."""
from __future__ import annotations

from copy import deepcopy
from functools import lru_cache
import json
from importlib.resources import files
import re

from jsonschema import Draft202012Validator

from cooking.cdm.canonical import CanonicalRecipe
from cooking.cdm.legacy import to_legacy_final_json
from cooking.cdm.phase_contract import PHASE_DEFINITIONS


def _public(value):
    if isinstance(value, dict):
        return {str(key): _public(item) for key, item in value.items() if not str(key).startswith("_")}
    if isinstance(value, list):
        return [_public(item) for item in value]
    return deepcopy(value)


def to_legacy_graph_json(source: CanonicalRecipe | dict) -> dict:
    if isinstance(source, CanonicalRecipe):
        source = to_legacy_final_json(source)
    elif "recipe_id" in source and "dish" not in source:
        source = {**source, "dish": {"dish_id": source["recipe_id"], "name": source.get("name", "")},
                  **({"device_type": source["device_profile"]} if source.get("device_profile", "generic") != "generic" else {})}
    document = {key: _public(source[key]) for key in ("dish", "ingredients", "tags", "phases", "abstracts", "steps") if key in source}
    if "device_type" in source:
        document["device_type"] = source["device_type"]
    if isinstance(document.get("phases"), list):
        document["phases"].sort(key=lambda phase: phase.get("ord", 0))
    if isinstance(document.get("abstracts"), dict):
        document["abstracts"] = dict(sorted(document["abstracts"].items(), key=lambda pair: int(pair[0]) if pair[0].isdigit() else 999))
    if isinstance(document.get("steps"), dict):
        def order(pair):
            match = re.search(r"_ph(\d+)_ab(\d+)$", pair[0])
            return (int(match[1]), int(match[2])) if match else (999, 999)
        document["steps"] = dict(sorted(document["steps"].items(), key=order))
    return document


def serialize_legacy_graph_json(document: dict) -> str:
    return json.dumps(document, ensure_ascii=False, indent=2)


@lru_cache(maxsize=1)
def _validator():
    path = files("cooking.cdm").joinpath("schemas/structured_recipe.schema.json")
    return Draft202012Validator(json.loads(path.read_text(encoding="utf-8")))


def validate_legacy_graph_json(document: dict, *, historical: bool = False) -> list[str]:
    """Return hard errors without changing input; writes remain strict by default."""
    labels = {"required": "缺少必填字段", "additionalProperties": "含有未允许的字段", "type": "字段类型不符合要求",
              "enum": "字段值不在允许范围", "pattern": "编号格式不符合要求", "minLength": "文本长度不足",
              "propertyNames": "分组键格式不符合要求", "minimum": "序号小于允许范围"}
    errors = [f"schema:{'/'.join(map(str, error.absolute_path))}: {labels.get(error.validator, '字段不符合既有结构约束')}；约束={error.validator_value}"
              for error in _validator().iter_errors(document)]
    if not isinstance(document, dict):
        return errors

    def internal(value, path=""):
        if isinstance(value, dict):
            for key, item in value.items():
                if str(key).startswith("_"):
                    errors.append(f"internal_field:{path}/{key}: 不允许内部字段")
                internal(item, f"{path}/{key}")
        elif isinstance(value, list):
            for i, item in enumerate(value):
                internal(item, f"{path}/{i}")
    internal(document)
    # Stop malformed shapes before semantic traversal; schema errors remain specific.
    if errors:
        return errors
    phases = document["phases"]
    if len(phases) != 3 or sorted(phase["ord"] for phase in phases) != [1, 2, 3]:
        errors.append("phases: 必须恰好包含序号为 1、2、3 的三个阶段")
    for phase in phases:
        expected = next((p for p in PHASE_DEFINITIONS if p["ord"] == phase["ord"]), None)
        if phase != expected and not historical:
            errors.append(f"phase_definition:{phase['ord']}: 阶段名称和描述必须与固定阶段定义一致")
        if historical and not phase["name"].strip():
            errors.append(f"phases/{phase['ord']}: 阶段名称不能为空")
    if not document["dish"]["name"].strip():
        errors.append("dish.name: 菜名不能为空")
    for i, tag in enumerate(document["tags"]):
        if not tag["dimension"].strip() or not tag["value"].strip():
            errors.append(f"tags/{i}: 标签维度与值不能为空")
    abstracts = document["abstracts"]
    if set(abstracts) - {"1", "2", "3"} or not abstracts.get("1") or not abstracts.get("2"):
        errors.append("abstracts: 仅允许阶段 1/2/3，阶段 1、2 必须非空")
    for order, group in abstracts.items():
        if any(not item["name"].strip() for item in group):
            errors.append(f"abstracts/{order}: 抽象步骤名称不能为空")
    dish_id = document["dish"]["dish_id"]
    expected_keys = {f"{dish_id}_ph{order}_ab{i}" for order, group in abstracts.items() for i in range(len(group))}
    if set(document["steps"]) != expected_keys:
        errors.append("steps.keys: 必须与各阶段抽象步骤的连续下标一一对应")
    for key, group in document["steps"].items():
        if not re.fullmatch(re.escape(dish_id) + r"_ph[123]_ab\d+", key):
            errors.append(f"steps.key:{key}: 分组编号不符合菜谱与阶段规则")
        if not group:
            errors.append(f"steps/{key}: 具体步骤分组不能为空")
        ids = [step["step_id"] for step in group]
        if ids != [f"s{i}" for i in range(len(group))]:
            errors.append(f"steps/{key}: 步骤编号必须按 s0、s1 连续且唯一")
        adjacency = {step["step_id"]: step["depends_on"] for step in group}
        for step in group:
            location = f"steps/{key}/{step['step_id']}"
            if not step["name"].strip():
                errors.append(f"{location}: 步骤名称不能为空")
            for state_name in ("input_state", "output_state"):
                state = step[state_name]
                if not historical and state["category"] not in {"ingredient", "seasoning", "intermediate"}:
                    errors.append(f"{location}/{state_name}: 状态类别不合法")
                if not state["name"].strip() and not (historical and state_name == "output_state"):
                    errors.append(f"{location}/{state_name}: 状态名称不能为空")
            for dependency in step["depends_on"]:
                if dependency not in adjacency or (not historical and dependency == step["step_id"]):
                    errors.append(f"{location}/depends_on: 只能引用同组其他步骤：{dependency}")
        # Kahn traversal detects cycles without recursion or interpreting cross-group names.
        pending = {sid: (set(deps) - ({sid} if historical else set())) & set(adjacency) for sid, deps in adjacency.items()}
        while pending:
            ready = {sid for sid, deps in pending.items() if not deps}
            if not ready:
                errors.append(f"steps/{key}/depends_on: 组内存在循环依赖")
                break
            pending = {sid: deps - ready for sid, deps in pending.items() if sid not in ready}
    return errors


def historical_graph_warnings(document: dict) -> list[str]:
    tolerances = historical_graph_tolerances(document)
    labels = {"phase_definition": "阶段定义差异", "state_category": "状态类别差异", "depends_on_self": "历史自环", "output_state": "空输出状态名称"}
    return ["历史数据按原样展示：" + "、".join(f"{labels[item['code']]} {item['count']} 处" for item in tolerances)
            + "；不影响分层图显示，未修改原始数据"] if tolerances else []


def historical_graph_tolerances(document: dict) -> list[dict]:
    """Aggregate ignored historical differences; never normalize or repair the document."""
    groups = {}
    def record(code, message):
        group = groups.setdefault(code, {"code": code, "count": 0, "examples": []})
        group["count"] += 1
        if len(group["examples"]) < 3:
            group["examples"].append(message)
    for phase in document.get("phases", []):
        expected = next((p for p in PHASE_DEFINITIONS if p["ord"] == phase["ord"]), None)
        if phase != expected:
            record("phase_definition", f"阶段 {phase['ord']}「{phase['name']}」定义为历史自定义文本，按原样展示")
    for key, steps in document.get("steps", {}).items():
        for step in steps:
            location = f"{key}/{step['step_id']}"
            for field in ("input_state", "output_state"):
                state = step[field]
                if state["category"] not in {"ingredient", "seasoning", "intermediate"}:
                    record("state_category", f"步骤 {location} 状态类别 {state['category']} 为历史值，按原样保留")
            for dependency in step["depends_on"]:
                if dependency == step["step_id"]:
                    record("depends_on_self", f"步骤 {location} 依赖自身，属历史数据，分层图不使用该字段")
            if not step["output_state"]["name"].strip():
                record("output_state", f"步骤 {location} 历史输出状态名称为空，按原样保留")
    return list(groups.values())
