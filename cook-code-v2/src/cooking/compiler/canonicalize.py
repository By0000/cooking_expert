from __future__ import annotations

from cooking.cdm.canonical import CanonicalRecipe
from cooking.cdm.types import (
    AbstractRef,
    Diagnostic,
    DiagnosticLocation,
    Edge,
    Ingredient,
    Phase,
    Provenance,
    Step,
    StepRef,
    StateRef,
    Tag,
)
from cooking.cdm.validation import validate_canonical_recipe


def _state(value: dict) -> StateRef:
    return StateRef(
        name=value["name"],
        category=value["category"],
        source=value["source"],
        produced_in=value["produced_in"],
    )


def _step(value: dict) -> Step:
    return Step(
        step_id=value["step_id"],
        name=value["name"],
        actions=list(value["actions"]),
        times=list(value["times"]),
        depends_on=list(value["depends_on"]),
        input_state=_state(value["input_state"]),
        output_state=_state(value["output_state"]),
    )


def to_canonical(structured: dict, provenance: Provenance, diagnostics: list[dict] | None = None) -> CanonicalRecipe:
    """Purely lift a frozen StructuredRecipe into Canonical Recipe IR."""
    dish = structured["dish"]
    recipe_id = dish["dish_id"]
    phase_ord_by_abstract: dict[str, int] = {}
    for phase_key, group in structured["abstracts"].items():
        phase_ord = int(phase_key)
        for abstract_index, _ in enumerate(group):
            phase_ord_by_abstract[f"{recipe_id}_ph{phase_ord}_ab{abstract_index}"] = phase_ord

    canonical_steps = {
        abstract_id: [_step(step) for step in group]
        for abstract_id, group in structured["steps"].items()
    }
    step_index: list[StepRef] = []
    edges: list[Edge] = []
    seq = 0
    # Preserve phase/abstract/step execution order while assigning a global zero-based index.
    ordered_abstract_ids = sorted(
        canonical_steps,
        key=lambda abstract_id: (
            phase_ord_by_abstract.get(abstract_id, 10**9),
            int(abstract_id.rsplit("_ab", 1)[1]) if "_ab" in abstract_id else 10**9,
        ),
    )
    for abstract_id in ordered_abstract_ids:
        phase_ord = phase_ord_by_abstract.get(abstract_id)
        if phase_ord is None:
            raise ValueError(f"step group is not declared in abstracts: {abstract_id}")
        group = canonical_steps[abstract_id]
        step_ids = {step.step_id for step in group}
        for step in group:
            step_index.append(StepRef(abstract_id, phase_ord, step.step_id, seq))
            seq += 1
            for dependency in step.depends_on:
                if dependency not in step_ids:
                    raise ValueError(f"depends_on target {dependency!r} is outside abstract {abstract_id}")
                edges.append(Edge(f"{abstract_id}/{step.step_id}", f"{abstract_id}/{dependency}"))

    recipe = CanonicalRecipe(
        schema_version="1.0",
        recipe_id=recipe_id,
        name=dish["name"],
        device_profile=structured.get("device_type", "generic"),
        ingredients=[Ingredient(**value) for value in structured["ingredients"]],
        tags=[Tag(**value) for value in structured["tags"]],
        phases=[Phase(**value) for value in structured["phases"]],
        abstracts={key: [AbstractRef(item["name"]) for item in group] for key, group in structured["abstracts"].items()},
        steps=canonical_steps,
        step_index=step_index,
        edges=edges,
        diagnostics=[
            Diagnostic(
                code=str(item.get("context", {}).get("code") or item.get("stage", "compiler_diagnostic")),
                severity=item["severity"],
                message=item["message"],
                location=DiagnosticLocation(
                    phase_ord=item.get("context", {}).get("phase_ord"),
                    abstract_id=item.get("context", {}).get("abstract_id"),
                    step_id=item.get("context", {}).get("step_id"),
                ),
            )
            for item in (diagnostics or [])
            if item.get("severity") in {"warning", "info"}
        ],
        provenance=provenance,
        source_ref=structured.get("source_ref", ""),
    )
    validate_canonical_recipe(recipe)
    return recipe
