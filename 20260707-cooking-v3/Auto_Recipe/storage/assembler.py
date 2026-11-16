"""
阶段7：输出组装。把标准化产物+结构化产物拼装成最终图谱JSON，剔除所有
内部调试字段（下划线前缀），格式对齐v3项目 graph_engine 五个写入方法的入参。
"""
from typing import Any


def _strip_internal_fields(d: dict) -> dict:
    return {k: v for k, v in d.items() if not k.startswith("_")}


def assemble_final_json(recipe: dict, structured: dict) -> dict[str, Any]:
    dish_id = recipe["dish_id"]

    phases_clean = [_strip_internal_fields(p) for p in structured["phases"]]

    abstracts_clean: dict[str, list[dict]] = {}
    for ord_, ab_list in structured["abstracts"].items():
        abstracts_clean[str(ord_)] = [_strip_internal_fields(a) for a in ab_list]

    steps_clean: dict[str, list[dict]] = {}
    for abstract_id, step_list in structured["steps"].items():
        steps_clean[abstract_id] = [_strip_internal_fields(s) for s in step_list]

    return {
        "dish": {"dish_id": dish_id, "name": recipe["name"]},
        "ingredients": recipe.get("ingredients", []),   # 保留结构化食材，供人工复核/后续检索参考
        "tags": structured["tags"],
        "phases": phases_clean,
        "abstracts": abstracts_clean,
        "steps": steps_clean,
    }
