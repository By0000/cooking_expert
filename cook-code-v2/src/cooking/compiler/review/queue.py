from __future__ import annotations

from typing import Any


def review_record(
    dish_id: str,
    recipe: dict,
    structured: dict,
    issues: list[dict],
    provenance: dict[str, Any] | None = None,
) -> dict:
    """Return a review handoff payload; persistence belongs to the application layer."""
    return {
        "dish_id": dish_id,
        "status": "pending_review",
        "recipe": recipe,
        "structured": structured,
        "issues": issues,
        "provenance": provenance or recipe.get("_source_provenance"),
        "resolution": {
            "note": "人工在此填写修复说明；如需直接改数据，修改上面 structured 字段后把 status 改为 resolved",
        },
    }
