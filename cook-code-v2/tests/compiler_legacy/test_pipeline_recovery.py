from cooking.compiler.pipeline import compile_recipe, prepare_refined_recipe, resume_from_review, run_from_refined
from cooking.compiler.review.queue import review_record
from cooking.compiler.structure.structurer import structure_recipe

from test_pipeline_integration import _register_full_success_handlers


RAW = {"name": "青椒炒肉丝", "recipeIngredient": ["青椒"], "recipeInstructions": ["切青椒", "炒菜", "装盘"]}


def _review_payload(fake_llm):
    _register_full_success_handlers(fake_llm)
    prepared = prepare_refined_recipe(raw_content=RAW, input_type="structured_json")
    recipe = prepared["recipe"]
    structured = structure_recipe(recipe)
    return review_record(recipe["dish_id"], recipe, structured, [{"severity": "error", "stage": "test", "message": "review fixture"}])


def test_resume_from_review_revalidates_and_finalizes_without_llm(fake_llm):
    reviewed = _review_payload(fake_llm)
    reviewed["status"] = "resolved"
    calls_before = list(fake_llm.call_log)
    result = resume_from_review(reviewed)
    assert result.status == "ok", result.diagnostics
    assert result.canonical is not None
    assert result.final_json["dish"]["dish_id"] == reviewed["dish_id"]
    assert fake_llm.call_log == calls_before


def test_resume_from_review_preserves_human_edits(fake_llm):
    reviewed = _review_payload(fake_llm)
    reviewed["status"] = "resolved"
    first_step = next(iter(reviewed["structured"]["steps"].values()))[0]
    first_step["name"] = "人工确认后的步骤名称"
    result = resume_from_review(reviewed)
    assert result.status == "ok", result.diagnostics
    assert any(step["name"] == "人工确认后的步骤名称" for group in result.final_json["steps"].values() for step in group)


def test_resume_from_review_returns_pending_review_when_edit_is_invalid(fake_llm):
    reviewed = _review_payload(fake_llm)
    reviewed["status"] = "resolved"
    first_step = next(iter(reviewed["structured"]["steps"].values()))[0]
    first_step["depends_on"] = ["not-in-this-abstract"]
    result = resume_from_review(reviewed)
    assert result.status == "pending_review"
    assert result.review["status"] == "pending_review"
    assert any(item["stage"] == "depends_on" for item in result.diagnostics)


def test_resume_from_review_returns_pending_review_for_missing_state_data(fake_llm):
    reviewed = _review_payload(fake_llm)
    reviewed["status"] = "resolved"
    first_step = next(iter(reviewed["structured"]["steps"].values()))[0]
    first_step.pop("input_state")
    result = resume_from_review(reviewed)
    assert result.status == "pending_review"
    assert any(item["stage"] == "state_chain" for item in result.diagnostics)


def test_refined_entry_runs_only_later_compiler_stages(fake_llm):
    _register_full_success_handlers(fake_llm)
    prepared = prepare_refined_recipe(raw_content=RAW, input_type="structured_json")
    before = len(fake_llm.call_log)
    result = run_from_refined(prepared["recipe"])
    assert result.status == "ok", result.diagnostics
    tasks = [entry["task"] for entry in fake_llm.call_log[before:]]
    assert "standardize" not in tasks
    assert "classify" not in tasks
    assert tasks and set(tasks) == {"structure"}


def test_unresolved_review_payload_is_not_resumed(fake_llm):
    reviewed = _review_payload(fake_llm)
    try:
        resume_from_review(reviewed)
    except ValueError as exc:
        assert "resolved" in str(exc)
    else:
        raise AssertionError("pending review must not resume before human resolution")


def test_source_provenance_is_identical_across_full_refined_and_review_resume(fake_llm):
    _register_full_success_handlers(fake_llm)
    full_result = compile_recipe(raw_content=RAW, input_type="structured_json")
    assert full_result.status == "ok", full_result.diagnostics
    prepared = prepare_refined_recipe(raw_content=RAW, input_type="structured_json")
    source_hash = prepared["provenance"]["source_hash"]
    assert full_result.canonical.provenance.source_hash == source_hash
    refined_result = run_from_refined(prepared["recipe"])
    assert refined_result.status == "ok", refined_result.diagnostics
    assert refined_result.canonical.provenance.source_hash == source_hash

    reviewed = _review_payload(fake_llm)
    reviewed["status"] = "resolved"
    resumed = resume_from_review(reviewed)
    assert resumed.status == "ok", resumed.diagnostics
    assert resumed.canonical.provenance.source_hash == source_hash
    assert [item.stage for item in full_result.canonical.provenance.stages] == ["adapt", "standardize", "refine", "structure", "validate", "finalize"]
    assert [item["stage"] for item in prepared["provenance"]["stages"]] == ["adapt", "standardize", "refine"]
    assert [item.stage for item in refined_result.canonical.provenance.stages][-3:] == ["structure", "validate", "finalize"]
    assert [item.stage for item in resumed.canonical.provenance.stages][-2:] == ["validate", "finalize"]
    assert all(item.input_hash.startswith("sha256:") and item.output_hash.startswith("sha256:") for item in full_result.canonical.provenance.stages)


def test_refined_resume_requires_explicit_source_provenance(fake_llm):
    _register_full_success_handlers(fake_llm)
    prepared = prepare_refined_recipe(raw_content=RAW, input_type="structured_json")
    recipe = dict(prepared["recipe"])
    recipe.pop("_source_provenance")
    try:
        run_from_refined(recipe)
    except ValueError as exc:
        assert "source provenance" in str(exc)
    else:
        raise AssertionError("refined resume must not hash the refined object as source")
