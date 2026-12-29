import json

from cooking.compiler.pipeline import compile_recipe


def test_pipeline_exposes_pending_review_handoff(fake_llm, monkeypatch):
    from test_pipeline_integration import _register_full_success_handlers, _make_structure_handler

    _register_full_success_handlers(fake_llm)
    fake_llm.register("structure", _make_structure_handler({"0": 2, "1": 2, "2": 2, "3": 2, "4": 2}))
    result = compile_recipe(raw_content={"name": "青椒炒肉丝", "recipeIngredient": ["青椒"], "recipeInstructions": ["切青椒", "炒菜", "装盘"]}, input_type="structured_json")
    assert result.status == "pending_review"
    assert result.review["status"] == "pending_review"
    assert any(issue["stage"] == "phase_coverage" for issue in result.review["issues"])


def test_pipeline_exposes_failed_handoff(fake_llm):
    fake_llm.register("standardize", json.dumps({"name": "坏菜谱", "ingredients": [], "steps": []}, ensure_ascii=False))
    result = compile_recipe(raw_content={"name": "坏菜谱", "steps": ["任意"]}, input_type="structured_json")
    assert result.status == "failed"
    assert result.stage == "standardize"
    assert result.failure["status"] == "pending_retry"
