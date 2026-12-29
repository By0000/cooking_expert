from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

from .types import AbstractRef, Diagnostic, Edge, Ingredient, Phase, Provenance, Step, StepRef, Tag


@dataclass(frozen=True)
class CanonicalRecipe:
    schema_version: Literal["1.0"]
    recipe_id: str
    name: str
    device_profile: Literal["robot", "steam_roast", "generic"]
    ingredients: list[Ingredient]
    tags: list[Tag]
    phases: list[Phase]
    abstracts: dict[str, list[AbstractRef]]
    steps: dict[str, list[Step]]
    step_index: list[StepRef]
    edges: list[Edge]
    diagnostics: list[Diagnostic]
    provenance: Provenance
    source_ref: str = ""


def canonical_dict(recipe: CanonicalRecipe) -> dict:
    from .types import model_dict

    return model_dict(recipe)


def canonical_from_dict(value: dict) -> CanonicalRecipe:
    """Restore a persisted Canonical document and validate before regenerating derivatives."""
    from .types import DiagnosticLocation, ProvenanceLLM, ProvenanceStage, StateRef
    from .validation import validate_canonical_recipe

    data = dict(value)
    for key, cls in (("ingredients", Ingredient), ("tags", Tag), ("phases", Phase), ("step_index", StepRef)):
        data[key] = [cls(**item) for item in value[key]]
    data["abstracts"] = {key: [AbstractRef(**item) for item in group] for key, group in value["abstracts"].items()}
    data["steps"] = {key: [Step(**{**item, "input_state": StateRef(**item["input_state"]),
                                  "output_state": StateRef(**item["output_state"])}) for item in group]
                     for key, group in value["steps"].items()}
    data["edges"] = [Edge(item["from"], item["to"], item.get("kind", "depends_on")) for item in value["edges"]]
    data["diagnostics"] = [Diagnostic(**{**item, "location": DiagnosticLocation(**item.get("location", {}))}) for item in value["diagnostics"]]
    provenance = value["provenance"]
    stages = [ProvenanceStage(**{**item, "llm": ProvenanceLLM(**item["llm"]) if item.get("llm") else None}) for item in provenance["stages"]]
    data["provenance"] = Provenance(**{**provenance, "stages": stages})
    recipe = CanonicalRecipe(**data)
    validate_canonical_recipe(recipe)
    return recipe
