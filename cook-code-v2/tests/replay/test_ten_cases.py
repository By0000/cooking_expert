from __future__ import annotations

import json
from pathlib import Path

import pytest

from cooking.cdm.validation import validate_external_structured
from cooking.compiler.validation.validator import validate_recipe_graph
from cooking.compiler.json_utils import LLMJsonError
import cooking.compiler.json_utils as json_utils
from replay.replay_harness import FIXTURES, execute_pair, load_fixture


HISTORICAL_CASES = [f"historical-{index:02d}" for index in range(1, 10)]


@pytest.mark.replay
@pytest.mark.parametrize("case", HISTORICAL_CASES)
def test_historical_stage_pair_executes_old_then_v2_with_ordered_responses(case):
    evidence = execute_pair(case)
    assert evidence["old_calls"], "legacy bridge must execute the compiler"
    assert len(evidence["old_calls"]) == len(evidence["v2_calls"])
    assert evidence["business_equal"], case
    assert all(item.provenance.kind == "derived_from_recorded_stage_artifact" for item in evidence["entries"])


@pytest.mark.replay
def test_historical_fixtures_have_frozen_hashes_and_business_features():
    manifest = json.loads((FIXTURES / "manifest.json").read_text(encoding="utf-8"))
    records = manifest["records"]
    assert len([record for record in records if record["stage"] == "03_refined"]) == 9
    assert len([record for record in records if record["stage"] == "04_structured"]) == 9
    for record in records:
        path = Path(__file__).parents[2] / record["path"]
        import hashlib
        assert "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest() == record["sha256"]
    for case in HISTORICAL_CASES:
        table = json.loads((FIXTURES / case / "responses.json").read_text(encoding="utf-8"))
        assert table["legacy_call_count"] == table["v2_call_count"] == len(table["responses"])
        assert table["responses"]
        for response in table["responses"]:
            assert response["task"] == "structure"
            assert response["legacy_request_hash"].startswith("sha256:")
            assert response["v2_request_hash"].startswith("sha256:")
            provenance = response["provenance"]
            assert provenance["kind"] == "derived_from_recorded_stage_artifact"
            assert provenance["source_sha256"].startswith("sha256:")
            assert provenance["related_source_sha256"].startswith("sha256:")
            assert provenance["field_paths"]
            payload = json.loads(response["payload"])
            def assert_no_algorithm_outputs(value):
                if isinstance(value, dict):
                    assert not ({"depends_on", "step_id", "edges", "diagnostics", "_structure_issues"} & value.keys())
                    for nested in value.values():
                        assert_no_algorithm_outputs(nested)
                elif isinstance(value, list):
                    for nested in value:
                        assert_no_algorithm_outputs(nested)
            assert_no_algorithm_outputs(payload)

    features = {}
    for case in HISTORICAL_CASES:
        refined, _, _, _ = load_fixture(case)
        report = refined.get("_refine_report", [])
        features[case] = {
            "missing_temperature": any("temperature" in item.get("task_category", []) and item.get("original") != item.get("refined")
                                       and any(token in item.get("refined", "") for token in ("℃", "°C", "度"))
                                       and not any(token in item.get("original", "") for token in ("℃", "°C", "度")) for item in report),
            "missing_time": any("time" in item.get("task_category", []) and item.get("applied_task") == "time"
                                 and item.get("original") != item.get("refined") for item in report),
            "missing_shape": any("shape" in item.get("task_category", []) and item.get("applied_task") == "shape"
                                  and item.get("original") != item.get("refined") for item in report),
            "missing_quantity": any(item.get("amount") is None for item in refined.get("ingredients", [])),
            "multi_step": len(refined.get("steps", [])) >= 5,
            "no_refinement_needed": any(item.get("applied_task") is None and item.get("original") == item.get("refined") for item in report),
        }
    selected = {
        "ordinary-recipe": "historical-01",
        "missing-temperature": next(case for case, value in features.items() if value["missing_temperature"]),
        "missing-time": next(case for case, value in features.items() if value["missing_time"]),
        "missing-quantity": next(case for case, value in features.items() if value["missing_quantity"]),
        "missing-shape": next(case for case, value in features.items() if value["missing_shape"]),
        "multi-step": next(case for case, value in features.items() if value["multi_step"]),
        "no-refinement-needed": next(case for case, value in features.items() if value["no_refinement_needed"]),
    }
    for scenario, case in selected.items():
        evidence = execute_pair(case)
        assert evidence["business_equal"], scenario


@pytest.mark.replay
def test_qingjiao_fixture_uses_refined_order_not_structured_order():
    case = next(case for case in HISTORICAL_CASES if load_fixture(case)[0]["name"] == "青椒炒肉丝")
    refined, structured, _, _ = load_fixture(case)
    assert refined["steps"][:3] == ["生姜切丝，蒜切片。", "青椒切丝，红椒切丝。", "猪肉切丝，加入3g盐、10g淀粉、10ml料酒，拌匀。"]
    assert structured["steps"]["dish_青椒炒肉丝_ph1_ab2"][0]["name"] == "生姜切丝，蒜切片。"
    evidence = execute_pair(case)
    assert evidence["business_equal"]


@pytest.mark.replay
def test_generator_never_emits_self_loops_or_cross_group_collision_edges():
    for case in HISTORICAL_CASES:
        evidence = execute_pair(case)
        structure = evidence["v2"]
        for abstract_id, steps in structure["steps"].items():
            for step in steps:
                assert step.get("step_id") not in step.get("depends_on", [])
                assert all(dep.startswith("s") for dep in step.get("depends_on", []))
        issues = validate_recipe_graph(structure)
        assert not [issue for issue in issues if issue.severity == "error"], case
        # Cross-abstract state reuse is a warning-only diagnostic until V2-4
        # defines an expressible global edge contract.
        assert all(issue.severity == "warning" for issue in issues)
    # The frozen potato/chicken fixture has a valid same-abstract edge: s1 -> s0.
    legal = execute_pair("historical-05")["v2"]
    group = next(steps for steps in legal["steps"].values()
                 if len(steps) > 1 and steps[1].get("depends_on") == [steps[0]["step_id"]])
    assert group[1]["depends_on"] == [group[0]["step_id"]]


def test_abnormal_and_malformed_cases_are_explicit_contract_tests(monkeypatch):
    abnormal = json.loads((FIXTURES / "abnormal-input" / "input.json").read_text(encoding="utf-8"))
    errors = validate_external_structured(abnormal)
    assert errors and "phases must be a list" in errors[0] and "TypeError" not in errors[0]
    malformed = (FIXTURES / "llm-malformed-response" / "input.json").read_text(encoding="utf-8")
    assert malformed.startswith("{") and not malformed.rstrip().endswith("}")
    monkeypatch.setattr(json_utils, "call_llm", lambda *args, **kwargs: malformed)
    with pytest.raises(LLMJsonError, match="重试耗尽"):
        json_utils.call_llm_json("structure", "sys", "prompt", max_retry=1)


@pytest.mark.replay
def test_historical_review_fixture_is_real_but_not_claimed_as_full_compiler_replay():
    review = json.loads((FIXTURES / "historical-real-sample" / "review.json").read_text(encoding="utf-8"))
    assert review["status"] == "resolved"
    assert {"recipe", "structured", "issues"} <= review.keys()
    assert "provenance" not in review

