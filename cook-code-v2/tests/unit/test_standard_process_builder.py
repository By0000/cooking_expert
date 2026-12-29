from __future__ import annotations

import hashlib
import json
import copy
from pathlib import Path

import jsonschema
import pytest

from cooking.process.builder import build_skeleton
from cooking.cdm.types import Provenance
from cooking.compiler.canonicalize import to_canonical
from cooking.llm.gateway import LLMGateway
from cooking.process.service import build_process, build_from_compile_result, write_process_result
from cooking.process.schema import STANDARD_PROCESS_SCHEMA, validate_v1_2_keys
from cooking.process.validator import StandardProcessError, validate_standard_process


ROOT = Path(__file__).resolve().parents[2]
BASELINE = ROOT / "tests" / "golden" / "baseline" / "standard_process"


def _canonical(graph: dict):
    return to_canonical(graph, Provenance("test", [], "sha256:test-source"))


def test_frozen_47_standard_process_skeletons_match_v12_contract():
    fixtures = sorted(BASELINE.glob("dish_*/expected_standard_process.json"))
    assert len(fixtures) == 47
    for expected_path in fixtures:
        fixture_dir = expected_path.parent
        graph_bytes = (fixture_dir / "source_graph.json").read_bytes()
        provenance = json.loads((fixture_dir / "provenance.json").read_text(encoding="utf-8"))
        assert hashlib.sha256(graph_bytes).hexdigest() == provenance["source_graph"]["sha256"]
        canonical = _canonical(json.loads(graph_bytes))
        expected = json.loads(expected_path.read_text(encoding="utf-8"))

        result = build_skeleton(canonical, "source_graph.json")

        assert result == expected, fixture_dir.name
        validate_v1_2_keys(result)
        jsonschema.validate(result, STANDARD_PROCESS_SCHEMA)


def test_current_process_service_rejects_historical_self_loop():
    fixture = next(
        path for path in BASELINE.glob("dish_*/source_graph.json")
        if any(step.get("step_id") in step.get("depends_on", [])
               for group in json.loads(path.read_text(encoding="utf-8"))["steps"].values()
               for step in group)
    )
    canonical = _canonical(json.loads(fixture.read_text(encoding="utf-8")))
    with pytest.raises(StandardProcessError, match="self-loop"):
        build_process(canonical)


def test_gateway_can_fill_content_without_changing_tree_structure():
    fixture = next(
        path for path in BASELINE.glob("dish_*/source_graph.json")
        if not any(step.get("step_id") in step.get("depends_on", [])
                   for group in json.loads(path.read_text(encoding="utf-8"))["steps"].values()
                   for step in group)
    )
    canonical = _canonical(json.loads(fixture.read_text(encoding="utf-8")))

    class FillProvider:
        def complete(self, *, model, messages, max_tokens=None):
            candidate = copy.deepcopy(json.loads(messages[-1]["content"])["skeleton"])
            candidate["root_function"]["name"] += "（标准工艺）"
            return json.dumps(candidate, ensure_ascii=False)

    gateway = LLMGateway(
        {"fake": FillProvider()},
        config={"routing": {"standard_process": "fake"}, "providers": {"fake": {"model": "fixture"}}},
        secrets={"llm": {"providers": {"fake": {"api_key": "test-only"}}}},
    )
    result = build_process(canonical, use_llm=True, gateway=gateway, max_retry=0)

    assert result.process.root_function["name"].endswith("（标准工艺）")
    assert result.process.root_function["function_id"] == f"F_{canonical.recipe_id}"
    assert result.metadata["generation_mode"] == "llm"
    assert result.metadata["llm"] == {"provider": "fake", "model": "fixture"}


def test_disabled_feature_uses_explicit_legacy_fallback():
    from cooking.compiler.pipeline import CompileResult

    marker = object()
    result = CompileResult(status="ok", stage="complete", canonical=None)
    fallback_calls = []
    outcome = build_from_compile_result(
        result,
        enabled=False,
        legacy_fallback=lambda compiler_result: fallback_calls.append(compiler_result) or marker,
    )
    assert outcome.status == "disabled"
    assert outcome.process is None
    assert outcome.fallback_output is marker
    assert fallback_calls == [result]


def test_validator_rejects_missing_canonical_step():
    fixture = next(BASELINE.glob("dish_*/expected_standard_process.json"))
    expected = json.loads(fixture.read_text(encoding="utf-8"))
    expected["root_function"]["children"].clear()
    graph = json.loads((fixture.parent / "source_graph.json").read_text(encoding="utf-8"))
    canonical = _canonical(graph)
    with pytest.raises(StandardProcessError, match="does not cover"):
        validate_standard_process(expected, canonical)


def test_validator_rejects_dependency_changed_after_projection():
    fixture = next(
        path for path in BASELINE.glob("dish_*/source_graph.json")
        if not any(step.get("step_id") in step.get("depends_on", [])
                   for group in json.loads(path.read_text(encoding="utf-8"))["steps"].values()
                   for step in group)
    )
    graph = json.loads(fixture.read_text(encoding="utf-8"))
    canonical = _canonical(graph)
    document = build_skeleton(canonical, "source_graph.json")
    leaf = document["root_function"]["children"][0]["children"][0]["children"][0]
    leaf["constraints"]["depends_on"] = ["invented"]
    with pytest.raises(StandardProcessError, match="dependencies differ"):
        validate_standard_process(document, canonical)
