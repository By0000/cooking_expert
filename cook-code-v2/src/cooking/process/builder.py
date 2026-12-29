from __future__ import annotations

from typing import Any

from cooking.cdm.canonical import CanonicalRecipe
from cooking.cdm.types import model_dict

from .ids import abstract_id, expected_leaf_source_key, leaf_id, root_id, stage_id


def _node(function_id: str, name: str, level: str, kind: str, layer: str, key: str,
          *, params: dict[str, Any] | None = None, inputs: dict[str, Any] | None = None,
          outputs: dict[str, Any] | None = None, constraints: dict[str, Any] | None = None,
          children: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    return {
        "function_id": function_id,
        "name": name,
        "level": level,
        "kind": kind,
        "source_ref": {"layer": layer, "key": key},
        "params": params or {},
        "inputs": inputs or {},
        "outputs": outputs or {},
        "constraints": constraints or {},
        "children": children or [],
    }


def build_skeleton(canonical: CanonicalRecipe, source_graph_ref: str) -> dict[str, Any]:
    """Build the frozen V1.2 function-tree skeleton from device-neutral Canonical IR."""
    recipe_id = canonical.recipe_id
    ordered_phases = sorted(canonical.phases, key=lambda phase: phase.ord)
    stage_nodes = []
    for phase in ordered_phases:
        phase_ord = phase.ord
        abstract_nodes = []
        for abstract_index, abstract in enumerate(canonical.abstracts.get(str(phase_ord), [])):
            group_key = f"{recipe_id}_ph{phase_ord}_ab{abstract_index}"
            leaves = []
            for step in canonical.steps[group_key]:
                step_id = step.step_id
                leaves.append(_node(
                    leaf_id(recipe_id, phase_ord, abstract_index, step_id),
                    step.name,
                    "L4",
                    "leaf",
                    "L4",
                    expected_leaf_source_key(recipe_id, phase_ord, abstract_index, step_id),
                    params={
                        "step_id": step_id,
                        "name": step.name,
                        "actions": list(step.actions),
                        "times": list(step.times),
                        "depends_on": list(step.depends_on),
                    },
                    inputs=model_dict(step.input_state),
                    outputs=model_dict(step.output_state),
                    constraints={"depends_on": list(step.depends_on)},
                ))
            abstract_nodes.append(_node(
                abstract_id(recipe_id, phase_ord, abstract_index),
                abstract.name,
                "L3",
                "abstract",
                "L3",
                f"{phase_ord}/{abstract_index}",
                children=leaves,
            ))
        stage_nodes.append(_node(
            stage_id(recipe_id, phase_ord),
            phase.name,
            "L2",
            "stage",
            "L2",
            str(phase_ord),
            params={"ord": phase_ord, "description": phase.description},
            children=abstract_nodes,
        ))

    return {
        "schema_version": "V1.2",
        "dish_id": recipe_id,
        "recipe_name": canonical.name,
        "source_graph_ref": source_graph_ref,
        "tags": [model_dict(item) for item in canonical.tags],
        "ingredients": [model_dict(item) for item in canonical.ingredients],
        "root_function": _node(
            root_id(recipe_id), canonical.name, "L0", "root", "L0", recipe_id,
            children=stage_nodes,
        ),
    }
