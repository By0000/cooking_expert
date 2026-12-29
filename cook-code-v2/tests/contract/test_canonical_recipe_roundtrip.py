from __future__ import annotations

import json
from pathlib import Path

from cooking.cdm.canonical import canonical_dict
from cooking.cdm.legacy import to_legacy_final_json
from cooking.cdm.types import Provenance
from cooking.cdm.validation import validate_canonical_recipe
from cooking.compiler.canonicalize import to_canonical
from cooking.infra.canonical import content_hash

ROOT = Path(__file__).resolve().parents[2]
BASELINE = ROOT / "tests" / "golden" / "baseline" / "compiler"


def _test_provenance(structured: dict) -> Provenance:
    return Provenance("gm-test", [], content_hash(structured))


def test_gm01_all_53_structured_recipes_roundtrip_exactly() -> None:
    files = sorted(BASELINE.glob("dish_*_graph.json"))
    assert len(files) == 53
    for path in files:
        structured = json.loads(path.read_text(encoding="utf-8"))
        canonical = to_canonical(structured, _test_provenance(structured))
        validate_canonical_recipe(canonical)
        assert to_legacy_final_json(canonical) == structured, path.name


def test_canonical_indexes_steps_and_scopes_dependencies_to_abstract() -> None:
    path = BASELINE / "dish_宫保鸡丁_graph.json"
    structured = json.loads(path.read_text(encoding="utf-8"))
    canonical = to_canonical(structured, _test_provenance(structured))
    projected = canonical_dict(canonical)

    expected_count = sum(len(group) for group in structured["steps"].values())
    assert len(projected["step_index"]) == expected_count
    assert [ref["seq"] for ref in projected["step_index"]] == list(range(expected_count))
    for edge in projected["edges"]:
        assert edge["from"].split("/", 1)[0] == edge["to"].split("/", 1)[0]


def test_canonical_has_explicit_generic_device_profile_for_legacy_missing_value() -> None:
    missing_device = next(
        json.loads(path.read_text(encoding="utf-8"))
        for path in sorted(BASELINE.glob("dish_*_graph.json"))
        if "device_type" not in json.loads(path.read_text(encoding="utf-8"))
    )
    canonical = to_canonical(missing_device, _test_provenance(missing_device))
    assert canonical.device_profile == "generic"
    assert "device_type" not in to_legacy_final_json(canonical)


def test_to_canonical_does_not_mutate_structured_input() -> None:
    path = BASELINE / "dish_宫保鸡丁_graph.json"
    structured = json.loads(path.read_text(encoding="utf-8"))
    before = json.loads(json.dumps(structured, ensure_ascii=False))
    to_canonical(structured, _test_provenance(structured))
    assert structured == before


def test_to_canonical_rejects_dependency_from_another_abstract() -> None:
    path = BASELINE / "dish_宫保鸡丁_graph.json"
    structured = json.loads(path.read_text(encoding="utf-8"))
    groups = list(structured["steps"].values())
    assert len(groups) >= 2 and groups[0] and groups[1]
    local_ids = {step["step_id"] for step in groups[0]}
    foreign_id = next((step["step_id"] for step in groups[1] if step["step_id"] not in local_ids), "foreign-step")
    groups[0][0]["depends_on"] = [foreign_id]
    try:
        to_canonical(structured, _test_provenance(structured))
    except ValueError as exc:
        assert "outside abstract" in str(exc)
    else:
        raise AssertionError("cross-abstract dependency must be rejected")


def test_canonical_edge_points_from_dependent_step_to_prerequisite() -> None:
    path = BASELINE / "dish_宫保鸡丁_graph.json"
    structured = json.loads(path.read_text(encoding="utf-8"))
    abstract_id, group = next((key, value) for key, value in structured["steps"].items() if len(value) >= 2)
    dependent, prerequisite = group[:2]
    for steps in structured["steps"].values():
        for step in steps:
            step["depends_on"] = []
    dependent["depends_on"] = [prerequisite["step_id"]]
    canonical = to_canonical(structured, _test_provenance(structured))
    edge = canonical_dict(canonical)["edges"][-1]
    assert edge == {
        "from": f"{abstract_id}/{dependent['step_id']}",
        "to": f"{abstract_id}/{prerequisite['step_id']}",
        "kind": "depends_on",
    }
