"""阶段2 标准化+食材结构化测试。"""
import json

import pytest

from cooking.compiler.adapters.base import RecipeDraft
from cooking.compiler.standardize.standardizer import standardize


def test_standardize_happy_path(fake_llm):
    fake_llm.register("standardize", json.dumps({
        "name": "青椒炒肉丝",
        "ingredients": [
            {"name": "青椒", "amount": 150, "unit": "g", "category": "ingredient"},
            {"name": "盐", "amount": None, "unit": "适量", "category": "seasoning"},
        ],
        "steps": ["青椒切丝。", "猪肉切丝腌制。"],
    }, ensure_ascii=False))

    draft = RecipeDraft(source_type="text", raw_text="青椒炒肉丝...")
    recipe = standardize(draft)

    assert recipe["dish_id"] == "dish_青椒炒肉丝"
    assert recipe["name"] == "青椒炒肉丝"
    assert len(recipe["ingredients"]) == 2
    assert recipe["ingredients"][1]["amount"] is None
    assert recipe["steps"] == ["青椒切丝。", "猪肉切丝腌制。"]


def test_standardize_invalid_category_falls_back_to_ingredient(fake_llm):
    """category不在STATE_CATEGORIES枚举里时应该兜底成ingredient，不能把LLM乱造的值直接写进去。"""
    fake_llm.register("standardize", json.dumps({
        "name": "test",
        "ingredients": [{"name": "x", "amount": 1, "unit": "g", "category": "不存在的分类"}],
        "steps": ["s1"],
    }, ensure_ascii=False))

    recipe = standardize(RecipeDraft(source_type="text", raw_text="test"))
    assert recipe["ingredients"][0]["category"] == "ingredient"


def test_standardize_missing_steps_raises(fake_llm):
    """steps为空时应该报错，而不是产出一个没有步骤的菜谱静默流入下一阶段。"""
    fake_llm.register("standardize", json.dumps({"name": "test", "ingredients": [], "steps": []}))

    with pytest.raises(ValueError):
        standardize(RecipeDraft(source_type="text", raw_text="test"))


def test_standardize_retries_on_malformed_json(fake_llm):
    """第一次返回非JSON文本，第二次才返回合法JSON，应该重试成功而不是直接失败。"""
    call_count = {"n": 0}

    def handler(prompt):
        call_count["n"] += 1
        if call_count["n"] == 1:
            return "这不是JSON"
        return json.dumps({"name": "test", "ingredients": [], "steps": ["s1"]})

    fake_llm.register("standardize", handler)
    recipe = standardize(RecipeDraft(source_type="text", raw_text="test"), max_retry=2)
    assert recipe["steps"] == ["s1"]
    assert call_count["n"] == 2
