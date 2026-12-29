from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path
from typing import Any, Callable

from cooking.llm.gateway import LLMGateway, set_default_gateway
from cooking.compiler.structure.structurer import structure_recipe
from cooking.cdm.types import Provenance

from .old_compiler import run_legacy_structure
from .ordered_replay import OrderedReplayTable, OrderedResponse
from .response_table import ResponseProvenance


ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "tests" / "replay" / "fixtures"


class FakeProvider:
    def __init__(self, table: OrderedReplayTable) -> None:
        self.table = table

    def complete(self, *, model: str, messages: list[dict[str, str]], max_tokens: int | None = None) -> str:
        return self.table.take("structure", messages[-1]["content"])


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def _step_lookup(refined: dict[str, Any]) -> dict[str, list[int]]:
    lookup: dict[str, list[int]] = {}
    for index, name in enumerate(refined["steps"]):
        lookup.setdefault(name, []).append(index)
    return lookup


def derive_responses(refined: dict[str, Any], structured: dict[str, Any], source_path: str, source_sha256: str) -> list[OrderedResponse]:
    """Derive fixed boundary payloads without copying deterministic graph fields."""
    name_indices = _step_lookup(refined)
    used: set[int] = set()
    phase_map: dict[int, int] = {}
    abstract_indices: dict[str, list[int]] = {}
    for ord_key, abstract_list in structured["abstracts"].items():
        phase_ord = int(ord_key)
        phase_indices: list[int] = []
        for abstract in abstract_list:
            abstract_id = abstract["_abstract_id"]
            indices: list[int] = []
            for generated in structured["steps"][abstract_id]:
                candidates = [i for i in name_indices.get(generated["name"], []) if i not in used]
                if not candidates:
                    raise AssertionError(f"cannot map structured step to refined order: {generated['name']}")
                index = candidates[0]
                used.add(index)
                phase_map[index] = phase_ord
                phase_indices.append(index)
                indices.append(index)
            abstract_indices[abstract_id] = indices

    refined_path = FIXTURES / Path(source_path).parent.name / "03_refined.json"
    import hashlib
    provenance = ResponseProvenance(
        "derived_from_recorded_stage_artifact", source_path, source_sha256,
        "join steps by exact name; map phase/local indexes in 03_refined source order; copy only tags, phase assignment, abstract grouping, actions/times/input_state/output_state/hint; omit step_id, depends_on, edges, diagnostics",
        refined_path.relative_to(ROOT).as_posix(),
        "sha256:" + hashlib.sha256(refined_path.read_bytes()).hexdigest(),
        ("04_structured.tags", "04_structured.abstracts", "04_structured.steps[].name/actions/times/input_state/output_state/_llm_depends_on_hint",
         "03_refined.steps[]", "03_refined.ingredients[]"),
    )
    entries: list[OrderedResponse] = [OrderedResponse("structure", _json(structured["tags"]), provenance)]
    entries.append(OrderedResponse("structure", _json({str(k): v for k, v in sorted(phase_map.items())}), provenance))
    for ord_key, abstract_list in structured["abstracts"].items():
        phase_indices = [i for i in range(len(refined["steps"])) if phase_map.get(i) == int(ord_key)]
        local_by_global = {global_index: local for local, global_index in enumerate(phase_indices)}
        clusters: dict[str, list[int]] = {}
        for abstract in abstract_list:
            clusters[abstract["name"]] = [local_by_global[index] for index in abstract_indices[abstract["_abstract_id"]]]
        entries.append(OrderedResponse("structure", _json(clusters), provenance))
        for abstract in abstract_list:
            abstract_id = abstract["_abstract_id"]
            payload = []
            group_local_by_global = {global_index: local_index for local_index, global_index in enumerate(sorted(abstract_indices[abstract_id]))}
            for global_index, generated in zip(abstract_indices[abstract_id], structured["steps"][abstract_id], strict=True):
                local_index = group_local_by_global[global_index]
                input_state = generated.get("input_state", {})
                output_state = generated.get("output_state", {})
                payload.append({
                    "local_index": local_index,
                    "actions": generated.get("actions", []),
                    "times": generated.get("times", []),
                    "input_state": {"name": input_state.get("name", ""), "category": input_state.get("category", "intermediate")},
                    "output_state": {"name": output_state.get("name", ""), "category": output_state.get("category", "intermediate")},
                    "uncertain_depends_on_hint": generated.get("_llm_depends_on_hint", ""),
                })
            entries.append(OrderedResponse("structure", _json(payload), provenance))
    return entries


def run_v2_structure(recipe: dict[str, Any], table: OrderedReplayTable) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    provider = FakeProvider(table)
    config = {"routing": {"structure": "replay"}, "providers": {"replay": {"model": "replay-model", "kind": "openai_compat"}}}
    gateway = LLMGateway({"replay": provider}, config=config, secrets={"llm": {"providers": {"replay": {"api_key": "replay-only"}}}})
    set_default_gateway(gateway)
    result = structure_recipe(recipe, max_retry=0)
    table.assert_consumed()
    return result, list(table.calls)


def normalize_business(value: dict[str, Any]) -> dict[str, Any]:
    """Exclude only graph fields whose semantics intentionally changed in the fix."""
    def clean(item: Any) -> Any:
        if isinstance(item, dict):
            return {k: clean(v) for k, v in item.items() if k not in {"depends_on", "_structure_issues", "_dependency_diagnostics"}}
        if isinstance(item, list):
            return [clean(v) for v in item]
        return item
    return clean(value)


def dependency_differences(old: dict[str, Any], new: dict[str, Any]) -> list[dict[str, Any]]:
    differences = []
    for abstract_id, old_steps in old.get("steps", {}).items():
        new_steps = new.get("steps", {}).get(abstract_id, [])
        for index, old_step in enumerate(old_steps):
            old_dep = old_step.get("depends_on", [])
            new_dep = new_steps[index].get("depends_on", []) if index < len(new_steps) else []
            if old_dep != new_dep:
                differences.append({"abstract_id": abstract_id, "step_index": index, "old": old_dep, "new": new_dep})
    return differences


def load_fixture(case: str) -> tuple[dict[str, Any], dict[str, Any], str, str]:
    refined_path = FIXTURES / case / "03_refined.json"
    structured_path = FIXTURES / case / "04_structured.json"
    refined = json.loads(refined_path.read_text(encoding="utf-8"))
    structured = json.loads(structured_path.read_text(encoding="utf-8"))
    import hashlib
    source_hash = "sha256:" + hashlib.sha256(structured_path.read_bytes()).hexdigest()
    return refined, structured, structured_path.relative_to(ROOT).as_posix(), source_hash


def execute_pair(case: str) -> dict[str, Any]:
    refined, expected, source_path, source_hash = load_fixture(case)
    response_path = FIXTURES / case / "responses.json"
    if not response_path.is_file():
        raise AssertionError(f"frozen replay response table is missing: {response_path}")
    frozen = json.loads(response_path.read_text(encoding="utf-8"))
    entries = [OrderedResponse(
        item["task"], item["payload"], ResponseProvenance(**item["provenance"]), item["legacy_request_hash"]
    ) for item in frozen["responses"]]
    old_table = OrderedReplayTable([replace(entry) for entry in entries])
    old, old_calls = run_legacy_structure(refined, old_table)
    old_table.assert_consumed()
    v2_entries = [replace(entry, request_hash=item["v2_request_hash"])
                  for entry, item in zip(entries, frozen["responses"], strict=True)]
    v2_table = OrderedReplayTable(v2_entries)
    v2, v2_calls = run_v2_structure(refined, v2_table)
    return {"old": old, "v2": v2, "expected": expected, "old_calls": old_calls, "v2_calls": v2_calls,
            "entries": entries, "business_equal": normalize_business(old) == normalize_business(v2),
            "dependency_differences": dependency_differences(old, v2)}


def freeze_response_case(case: str) -> dict[str, Any]:
    """Capture both compiler prompt fingerprints and persist only derived payloads."""
    refined, expected, source_path, source_hash = load_fixture(case)
    entries = derive_responses(refined, expected, source_path, source_hash)
    legacy_table = OrderedReplayTable([replace(entry) for entry in entries], capture=True)
    old, _ = run_legacy_structure(refined, legacy_table)
    legacy_table.assert_consumed()
    v2_table = OrderedReplayTable([replace(entry, request_hash=None) for entry in legacy_table.entries], capture=True)
    v2, _ = run_v2_structure(refined, v2_table)
    v2_table.assert_consumed()
    records = []
    for legacy, current in zip(legacy_table.entries, v2_table.entries, strict=True):
        records.append({
            "task": legacy.task,
            "payload": legacy.payload,
            "legacy_request_hash": legacy.request_hash,
            "v2_request_hash": current.request_hash,
            "provenance": {
                "kind": legacy.provenance.kind,
                "source_file": legacy.provenance.source_file,
                "source_sha256": legacy.provenance.source_sha256,
                "conversion_rule": legacy.provenance.conversion_rule,
                "related_source_file": legacy.provenance.related_source_file,
                "related_source_sha256": legacy.provenance.related_source_sha256,
                "field_paths": list(legacy.provenance.field_paths),
            },
        })
    artifact = {"schema": "GM-01b-derived-response-table-1", "fixture": case,
                "legacy_call_count": len(legacy_table.calls), "v2_call_count": len(v2_table.calls), "responses": records}
    target = FIXTURES / case / "responses.json"
    target.write_text(json.dumps(artifact, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {"case": case, "calls": len(records), "business_equal": normalize_business(old) == normalize_business(v2)}

