from __future__ import annotations

from cooking.cdm.refined import RefinedRecipe
from cooking.cdm.standardized import StandardizedRecipe
from cooking.cdm.structured import StructuredRecipe
from cooking.cdm.types import AbstractRef, Ingredient, Phase, Step, StateRef, Tag, model_dict


def _extras(value: dict, known: set[str]) -> dict:
    return {key: item for key, item in value.items() if key not in known}


def _ingredients(values: list[dict]) -> list[Ingredient]:
    result = []
    for value in values:
        category = value.get("category", "ingredient")
        if category not in {"ingredient", "seasoning"}:
            raise ValueError(f"unsupported ingredient category: {category!r}")
        result.append(Ingredient(str(value["name"]), value.get("amount"), str(value.get("unit", "")), category))
    return result


def as_standardized(value: dict) -> StandardizedRecipe:
    if not isinstance(value.get("steps"), list) or not all(isinstance(step, str) for step in value["steps"]):
        raise TypeError("standardized steps must be a list of strings")
    return StandardizedRecipe(
        str(value["dish_id"]),
        str(value["name"]),
        _ingredients(value.get("ingredients", [])),
        list(value["steps"]),
        _extras(value, {"dish_id", "name", "ingredients", "steps"}),
    )


def as_refined(value: dict) -> RefinedRecipe:
    if not isinstance(value.get("steps"), list) or not all(isinstance(step, str) for step in value["steps"]):
        raise TypeError("refined steps must be a list of strings")
    return RefinedRecipe(
        str(value["dish_id"]),
        str(value["name"]),
        _ingredients(value.get("ingredients", [])),
        list(value["steps"]),
        list(value.get("_refine_report", [])),
        _extras(value, {"dish_id", "name", "ingredients", "steps", "_refine_report"}),
    )


def as_structured(value: dict, recipe: dict) -> StructuredRecipe:
    dish = {"dish_id": str(recipe["dish_id"]), "name": str(recipe["name"])}
    abstracts = {
        str(phase): [AbstractRef(str(item["name"])) for item in items]
        for phase, items in value["abstracts"].items()
    }
    steps: dict[str, list[Step]] = {}
    for abstract_id, group in value["steps"].items():
        steps[abstract_id] = []
        for item in group:
            steps[abstract_id].append(Step(
                step_id=str(item["step_id"]), name=str(item["name"]),
                actions=list(item.get("actions", [])), times=list(item.get("times", [])),
                depends_on=list(item.get("depends_on", [])),
                input_state=StateRef(**item["input_state"]),
                output_state=StateRef(**item["output_state"]),
            ))
    return StructuredRecipe(
        dish=dish,
        ingredients=_ingredients(value.get("ingredients", recipe.get("ingredients", []))),
        tags=[Tag(**item) for item in value["tags"]],
        phases=[Phase(**{key: item.get(key, "") for key in ("name", "ord", "description")}) for item in value["phases"]],
        abstracts=abstracts,
        steps=steps,
        device_type=value.get("device_type"),
        extras=_extras(value, {"dish", "ingredients", "tags", "phases", "abstracts", "steps", "device_type"}),
    )


def legacy_recipe(value: StandardizedRecipe | RefinedRecipe) -> dict:
    result = model_dict(value)
    extras = result.pop("extras", {})
    result.update(extras)
    return result


def legacy_structured(value: StructuredRecipe) -> dict:
    result = model_dict(value)
    extras = result.pop("extras", {})
    result.update(extras)
    return result

