from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal

from .types import Ingredient, Tag


@dataclass(frozen=True)
class StandardProcessIR:
    schema_version: Literal["V1.2"]
    dish_id: str
    recipe_name: str
    source_graph_ref: str
    tags: list[Tag]
    ingredients: list[Ingredient]
    root_function: dict[str, Any]
