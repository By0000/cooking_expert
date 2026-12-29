from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Literal

from cooking.core.errors import MissingEffectiveFingerprint
from cook_data_core.models import AssetEnvelope, AssetRef, GraphProjectionRef, Provenance, ProvenanceInput, RevisionMeta

AssetKind = Literal["recipe", "process", "device", "video", "artifact"]

FINGERPRINT_FIELD: dict[str, str] = {
    "recipe": "semantic_fingerprint",
    "process": "semantic_fingerprint",
    "device": "content_hash",
    "video": "content_hash",
}


__all__ = ["AssetEnvelope", "AssetRef", "GraphProjectionRef", "Provenance", "ProvenanceInput", "RevisionMeta", "effective_fingerprint"]


def effective_fingerprint(ref: AssetRef) -> str:
    try:
        field = FINGERPRINT_FIELD[ref.kind]
    except KeyError as exc:
        raise MissingEffectiveFingerprint(f"{ref.kind}:{ref.asset_id} 没有派生指纹规则") from exc
    value = getattr(ref, field)
    if not value:
        raise MissingEffectiveFingerprint(f"{ref.kind}:{ref.asset_id} 缺少 {field}")
    return value
