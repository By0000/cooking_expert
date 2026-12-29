from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .types import Ingredient


@dataclass(frozen=True)
class RefinedRecipe:
    dish_id: str
    name: str
    ingredients: list[Ingredient]
    steps: list[str]
    _refine_report: list[dict[str, Any]] = field(default_factory=list)
    extras: dict[str, Any] = field(default_factory=dict)
