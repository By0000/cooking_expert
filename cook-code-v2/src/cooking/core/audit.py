from __future__ import annotations

from datetime import datetime, timezone
from typing import Any


def audit_event(event: str, *, details: dict[str, Any] | None = None) -> dict[str, Any]:
    """Build an audit record; persistence is deliberately deferred to a later phase."""
    return {"event": event, "details": details or {}, "created_at": datetime.now(timezone.utc).isoformat()}
