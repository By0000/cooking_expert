from __future__ import annotations

from cooking.cdm.canonical import CanonicalRecipe
from cooking.cdm.types import model_dict


def to_legacy_final_json(canonical: CanonicalRecipe) -> dict:
    """Project Canonical Recipe IR back to the frozen V1 final_json shape."""
    return {
        **({"device_type": canonical.device_profile} if canonical.device_profile != "generic" else {}),
        "dish": {"dish_id": canonical.recipe_id, "name": canonical.name},
        "ingredients": [model_dict(item) for item in canonical.ingredients],
        "tags": [model_dict(item) for item in canonical.tags],
        "phases": [model_dict(item) for item in canonical.phases],
        "abstracts": {
            phase_ord: [model_dict(item) for item in group]
            for phase_ord, group in canonical.abstracts.items()
        },
        "steps": {
            abstract_id: [model_dict(item) for item in group]
            for abstract_id, group in canonical.steps.items()
        },
    }
