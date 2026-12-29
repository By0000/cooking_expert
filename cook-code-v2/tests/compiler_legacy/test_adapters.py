"""阶段1 输入适配层测试。纯代码逻辑，不涉及LLM，不需要fake_llm。"""
from cooking.compiler.adapters.dispatcher import dispatch_raw
from cooking.compiler.adapters.structured_json_adapter import adapt_structured_json
from cooking.compiler.adapters.text_adapter import adapt_text


def test_structured_json_v3_style_fields():
    draft = adapt_structured_json({
        "name": "青椒炒肉丝",
        "recipeIngredient": ["150g青椒", "500g猪肉"],
        "recipeInstructions": ["青椒切丝。", "猪肉切丝腌制。"],
    })
    assert draft.source_type == "structured_json"
    assert draft.hint_name == "青椒炒肉丝"
    assert draft.hint_ingredients == ["150g青椒", "500g猪肉"]
    assert draft.hint_steps == ["青椒切丝。", "猪肉切丝腌制。"]
    assert "青椒炒肉丝" in draft.raw_text


def test_structured_json_alt_field_names():
    """兼容 ingredients/steps 这种非schema.org字段名。"""
    draft = adapt_structured_json({"name": "test", "ingredients": ["a"], "steps": ["b"]})
    assert draft.hint_ingredients == ["a"]
    assert draft.hint_steps == ["b"]


def test_text_adapter_detects_markdown():
    draft = adapt_text("# 青椒炒肉丝\n\n食材：...", source_ref="recipe.md")
    assert draft.source_type == "markdown"
    assert draft.hint_name == "recipe"


def test_text_adapter_plain_text():
    draft = adapt_text("青椒炒肉丝\n食材：...")
    assert draft.source_type == "text"


def test_dispatch_raw_routes_by_input_type():
    draft = dispatch_raw({"name": "x", "steps": ["s1"]}, "structured_json")
    assert draft.source_type == "structured_json"

    draft2 = dispatch_raw("纯文本菜谱", "text")
    assert draft2.source_type == "text"
