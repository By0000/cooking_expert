from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Artifact:
    """Typed envelope for either device's opaque execution payload."""

    recipe_id: str
    device_id: str
    schema_name: str
    schema_version: str
    payload: dict[str, Any]
