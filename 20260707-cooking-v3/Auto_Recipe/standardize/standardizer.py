"""
阶段2：标准化 + 食材结构化。

输入 RecipeDraft，输出统一的 recipe dict：
  {"dish_id", "name", "ingredients": [{name,amount,unit,category}], "steps": [str]}

dish_id 在这一步生成（基于菜名的拼音/哈希占位，当前用简化规则），后续所有层级
写入都以它为主键，对齐 v3 项目 create_dish 的 dish_id 语义。
"""
import os
import re
from typing import Any

from adapters.base import RecipeDraft
from config.constants import STATE_CATEGORIES
from llm.json_utils import call_llm_json
from standardize.prompts import STANDARDIZE_SYSTEM, build_standardize_prompt


def _path_stem(ref: str) -> str:
    return os.path.splitext(os.path.basename(ref))[0] if ref else "unknown"


def _slugify_name(name: str, fallback_ref: str) -> str:
    """生成 dish_id。中文菜名场景下没有稳定的转拼音方案，暂时用简单清洗+去重后缀。
    【可升级点】后续可以换成拼音库或让 LLM 一并给出规范英文 slug。"""
    base = re.sub(r"[^\w一-鿿]+", "_", name).strip("_") or _path_stem(fallback_ref)
    return f"dish_{base}"


def _normalize_ingredient(item: dict) -> dict:
    return {
        "name": str(item.get("name", "")).strip(),
        "amount": item.get("amount"),
        "unit": str(item.get("unit", "")).strip(),
        "category": item.get("category") if item.get("category") in STATE_CATEGORIES else "ingredient",
    }


def standardize(draft: RecipeDraft, max_retry: int = 2) -> dict[str, Any]:
    prompt = build_standardize_prompt(
        draft.raw_text, draft.hint_name, draft.hint_ingredients, draft.hint_steps
    )
    result = call_llm_json("standardize", STANDARDIZE_SYSTEM, prompt, max_retry=max_retry)

    name = str(result.get("name") or draft.hint_name or "").strip()
    ingredients = [_normalize_ingredient(i) for i in result.get("ingredients", []) if isinstance(i, dict)]
    steps = [str(s).strip() for s in result.get("steps", []) if str(s).strip()]

    if not name or not steps:
        raise ValueError(f"标准化结果缺少必要字段: name={name!r}, steps数={len(steps)}")

    return {
        "dish_id": _slugify_name(name, draft.source_ref),
        "name": name,
        "ingredients": ingredients,
        "steps": steps,
    }
