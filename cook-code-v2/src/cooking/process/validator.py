from __future__ import annotations

import jsonschema

from cooking.cdm.canonical import CanonicalRecipe
from cooking.cdm.validation import validate_canonical_recipe

from .ids import expected_leaf_source_key, parse_leaf_source_key
from .schema import STANDARD_PROCESS_SCHEMA, validate_v1_2_keys


class StandardProcessError(ValueError):
    """Raised when a Standard Process document violates V1.2 invariants."""


def validate_standard_process(document: dict, canonical: CanonicalRecipe | None = None) -> None:
    try:
        validate_v1_2_keys(document)
        jsonschema.validate(document, STANDARD_PROCESS_SCHEMA)
    except (ValueError, jsonschema.ValidationError) as exc:
        raise StandardProcessError(f"Standard Process V1.2 schema validation failed: {exc}") from exc

    if document["schema_version"] != "V1.2":
        raise StandardProcessError("schema_version must remain V1.2")

    seen_ids: set[str] = set()
    seen_leaf_keys: set[str] = set()
    leaves_by_key: dict[str, dict] = {}

    def visit(node: dict, parent_id: str | None = None, expected_level: str | None = None) -> None:
        function_id = node["function_id"]
        if function_id in seen_ids:
            raise StandardProcessError(f"duplicate function_id: {function_id}")
        seen_ids.add(function_id)
        if expected_level is not None and (node["level"] != expected_level or node["kind"] != {
            "L2": "stage", "L3": "abstract", "L4": "leaf"
        }[expected_level]):
            raise StandardProcessError(f"invalid tree level/kind at {function_id}")
        if parent_id is not None and not function_id.startswith(parent_id + "_"):
            raise StandardProcessError(f"function_id is outside parent namespace: {function_id}")

        source_ref = node["source_ref"]
        if source_ref["layer"] != node["level"]:
            raise StandardProcessError(f"source_ref layer differs from node level: {function_id}")
        if node["level"] == "L4":
            parsed = parse_leaf_source_key(source_ref["key"])
            if parsed is None:
                raise StandardProcessError(f"invalid leaf source_ref: {source_ref['key']}")
            group_key, step_id = parsed
            expected_id = f"F_{group_key.rsplit('_ph', 1)[0]}_P{group_key.split('_ph', 1)[1].split('_ab', 1)[0]}_A{group_key.rsplit('_ab', 1)[1]}_S{step_id}"
            if function_id != expected_id:
                raise StandardProcessError(f"leaf ID does not match source_ref: {function_id}")
            seen_leaf_keys.add(source_ref["key"])
            leaves_by_key[source_ref["key"]] = node
        for child in node["children"]:
            level = {"L0": "L2", "L2": "L3", "L3": "L4"}.get(node["level"])
            if level is None:
                raise StandardProcessError(f"leaf cannot have children: {function_id}")
            visit(child, function_id, level)

    root = document["root_function"]
    if root["level"] != "L0" or root["kind"] != "root" or root["function_id"] != f"F_{document['dish_id']}":
        raise StandardProcessError("root identity is inconsistent with dish_id")
    visit(root)

    if canonical is not None:
        validate_canonical_recipe(canonical)
        expected = {
            expected_leaf_source_key(canonical.recipe_id, phase_ord, abstract_index, step.step_id)
            for phase_ord, abstracts in canonical.abstracts.items()
            for abstract_index, _ in enumerate(abstracts)
            for step in canonical.steps[f"{canonical.recipe_id}_ph{phase_ord}_ab{abstract_index}"]
        }
        if seen_leaf_keys != expected:
            raise StandardProcessError(
                f"function tree does not cover Canonical steps: missing={sorted(expected - seen_leaf_keys)}, "
                f"extra={sorted(seen_leaf_keys - expected)}"
            )
        for phase_ord, abstracts in canonical.abstracts.items():
            for abstract_index, _ in enumerate(abstracts):
                group_key = f"{canonical.recipe_id}_ph{phase_ord}_ab{abstract_index}"
                for step in canonical.steps[group_key]:
                    key = f"{group_key}/{step.step_id}"
                    leaf = leaves_by_key[key]
                    params = leaf["params"]
                    if params.get("step_id") != step.step_id:
                        raise StandardProcessError(f"leaf step_id differs from Canonical: {key}")
                    canonical_dependencies = list(step.depends_on)
                    if params.get("depends_on") != canonical_dependencies or leaf["constraints"].get("depends_on") != canonical_dependencies:
                        raise StandardProcessError(f"leaf dependencies differ from Canonical: {key}")
        for edge in canonical.edges:
            if edge.from_ == edge.to:
                raise StandardProcessError("Canonical dependency self-loop cannot be projected")
            if edge.kind != "depends_on" or edge.from_.split("/", 1)[0] != edge.to.split("/", 1)[0]:
                raise StandardProcessError("cross-abstract Canonical dependencies are not supported by the V1.2 tree")
        _validate_dependency_cycles(canonical)


def _validate_dependency_cycles(canonical: CanonicalRecipe) -> None:
    for abstract_id, steps in canonical.steps.items():
        graph = {step.step_id: step.depends_on for step in steps}
        active: set[str] = set()
        complete: set[str] = set()

        def visit(step_id: str) -> None:
            if step_id in active:
                raise StandardProcessError(f"dependency cycle in {abstract_id}: {step_id}")
            if step_id in complete:
                return
            active.add(step_id)
            for dependency in graph[step_id]:
                visit(dependency)
            active.remove(step_id)
            complete.add(step_id)

        for step_id in graph:
            visit(step_id)

