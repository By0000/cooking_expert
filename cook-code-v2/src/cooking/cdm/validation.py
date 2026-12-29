from __future__ import annotations

import re
from typing import Any
import jsonschema

from .canonical import CanonicalRecipe


def validate_external_structured(value: Any) -> list[str]:
    """Return explainable schema errors for external structured artifacts."""
    from cooking.compiler.validation.schema import PHASES_SCHEMA

    if not isinstance(value, dict):
        return ["structured artifact must be an object"]
    try:
        jsonschema.validate(value.get("phases"), PHASES_SCHEMA)
    except jsonschema.ValidationError as exc:
        return [f"phases must be a list of phase objects: {exc.message}"]
    return []

_ABSTRACT_KEY = re.compile(r"^(?P<recipe_id>dish_.+)_ph(?P<phase>[1-9][0-9]*)_ab(?P<index>[0-9]+)$")


def validate_canonical_recipe(recipe: CanonicalRecipe) -> None:
    """Validate cross-field invariants that JSON Schema cannot express."""
    if not recipe.recipe_id.startswith("dish_") or not recipe.name:
        raise ValueError("canonical recipe id/name is invalid")
    phase_ords = [phase.ord for phase in recipe.phases]
    if phase_ords != list(range(1, len(phase_ords) + 1)):
        raise ValueError("canonical phase ordinals must be continuous from 1")

    expected_groups: set[str] = set()
    for phase_key, abstracts in recipe.abstracts.items():
        if not phase_key.isdigit() or int(phase_key) not in phase_ords:
            raise ValueError(f"abstract phase key is undeclared: {phase_key}")
        for index, _ in enumerate(abstracts):
            expected_groups.add(f"{recipe.recipe_id}_ph{int(phase_key)}_ab{index}")
    if set(recipe.steps) != expected_groups:
        raise ValueError("abstracts and step groups do not match")

    step_refs: set[str] = set()
    for abstract_id, steps in recipe.steps.items():
        match = _ABSTRACT_KEY.fullmatch(abstract_id)
        if not match or match.group("recipe_id") != recipe.recipe_id:
            raise ValueError(f"step group key does not match recipe_id: {abstract_id}")
        ids = [step.step_id for step in steps]
        if len(ids) != len(set(ids)):
            raise ValueError(f"duplicate step_id in abstract {abstract_id}")
        step_refs.update(f"{abstract_id}/{step_id}" for step_id in ids)
        for step in steps:
            # Historical GM-01 artifacts are intentionally round-trippable even
            # when they contain inherited self-loops. The V2 compiler validator
            # rejects those edges before finalization; this adapter preserves the
            # frozen artifact for compatibility evidence.
            if not set(step.depends_on).issubset(ids):
                raise ValueError(f"depends_on crosses abstract boundary: {abstract_id}/{step.step_id}")

    index_refs = [f"{entry.abstract_id}/{entry.step_id}" for entry in recipe.step_index]
    if len(index_refs) != len(set(index_refs)) or set(index_refs) != step_refs:
        raise ValueError("step_index must cover every step exactly once")
    seq = [entry.seq for entry in recipe.step_index]
    if seq != list(range(len(seq))):
        raise ValueError("step_index seq values must be global and contiguous from 0")

    edge_pairs = {(edge.from_, edge.to) for edge in recipe.edges}
    expected_edges = {
        (f"{abstract_id}/{step.step_id}", f"{abstract_id}/{dependency}")
        for abstract_id, steps in recipe.steps.items()
        for step in steps
        for dependency in step.depends_on
    }
    if edge_pairs != expected_edges or any(edge.from_ not in step_refs or edge.to not in step_refs for edge in recipe.edges):
        raise ValueError("depends_on edges and step endpoints do not match")
