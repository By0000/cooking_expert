from typing import Any


def _strip_internal_fields(value: dict) -> dict:
    return {key: item for key, item in value.items() if not key.startswith("_")}


def assemble_final_json(recipe: dict, structured: dict) -> dict[str, Any]:
    """Preserve the legacy final_json shape without writing it to disk."""
    return {
        "dish": {"dish_id": recipe["dish_id"], "name": recipe["name"]},
        "ingredients": recipe.get("ingredients", []),
        "tags": structured["tags"],
        "phases": [_strip_internal_fields(phase) for phase in structured["phases"]],
        "abstracts": {
            str(order): [_strip_internal_fields(item) for item in group]
            for order, group in structured["abstracts"].items()
        },
        "steps": {
            key: [_strip_internal_fields(step) for step in group]
            for key, group in structured["steps"].items()
        },
    }
