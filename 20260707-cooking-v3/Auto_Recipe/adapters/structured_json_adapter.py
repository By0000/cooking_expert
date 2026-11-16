"""
结构化 JSON 输入适配器，兼容两种常见形态：
1) v3 项目 workspace/recipes/*.json 的 schema.org 风格：
   {"id", "name", "recipeIngredient": [str], "recipeInstructions": [str]}
2) 已经是 {name, ingredients, steps} 的中间格式（黄江勇项目 main.py 里的输入形态）

字段名不同但语义一致，这里做一次纯规则映射，不调用LLM。
"""
import json
from pathlib import Path
from typing import Any

from adapters.base import RecipeDraft

# 允许的字段名变体：目标字段 -> 可能出现的原始字段名列表
_NAME_KEYS = ["name", "title", "dish_name"]
_INGREDIENT_KEYS = ["recipeIngredient", "ingredients", "ingredient_list"]
_STEP_KEYS = ["recipeInstructions", "steps", "instructions", "step_list"]


def _first_present(data: dict, keys: list[str], default: Any):
    for k in keys:
        if k in data and data[k]:
            return data[k]
    return default


def adapt_structured_json(data: dict, source_ref: str = "") -> RecipeDraft:
    name = _first_present(data, _NAME_KEYS, "")
    ingredients = _first_present(data, _INGREDIENT_KEYS, [])
    steps = _first_present(data, _STEP_KEYS, [])

    # ingredients/steps 里如果混入了非字符串元素（如已结构化的 dict），转成字符串兜底
    ingredients = [i if isinstance(i, str) else json.dumps(i, ensure_ascii=False) for i in ingredients]
    steps = [s if isinstance(s, str) else json.dumps(s, ensure_ascii=False) for s in steps]

    raw_text = f"菜名：{name}\n食材：{'、'.join(ingredients)}\n步骤：\n" + "\n".join(
        f"{i + 1}. {s}" for i, s in enumerate(steps)
    )

    return RecipeDraft(
        source_type="structured_json",
        raw_text=raw_text,
        hint_name=name,
        hint_ingredients=ingredients,
        hint_steps=steps,
        source_ref=source_ref,
    )


def adapt_structured_json_file(file_path: str) -> RecipeDraft:
    data = json.loads(Path(file_path).read_text(encoding="utf-8"))
    return adapt_structured_json(data, source_ref=file_path)
