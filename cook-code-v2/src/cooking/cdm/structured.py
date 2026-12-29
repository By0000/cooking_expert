from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .types import AbstractRef, Ingredient, Phase, Step, Tag


@dataclass(frozen=True)
class StructuredRecipe:
    dish: dict[str, str]
    ingredients: list[Ingredient]
    tags: list[Tag]
    phases: list[Phase]
    abstracts: dict[str, list[AbstractRef]]
    steps: dict[str, list[Step]]
    device_type: str | None = None
    extras: dict[str, Any] = field(default_factory=dict)
