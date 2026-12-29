from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class RecipeDraft:
    source_type: str
    raw_text: str
    hint_name: str = ""
    hint_ingredients: list[dict[str, Any]] = field(default_factory=list)
    hint_steps: list[str] = field(default_factory=list)
    source_ref: str = ""
