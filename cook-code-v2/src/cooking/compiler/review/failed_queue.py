from __future__ import annotations

import traceback


def failed_record(dish_id: str, stage: str, error: Exception, context: dict) -> dict:
    """Return a failed handoff payload; persistence is owned outside Compiler."""
    return {
        "dish_id": dish_id,
        "stage": stage,
        "error_type": type(error).__name__,
        "error_message": str(error),
        "traceback": traceback.format_exc(),
        "context": context,
        "status": "pending_retry",
    }
