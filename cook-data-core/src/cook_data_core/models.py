from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Literal

AssetKind = Literal["recipe", "process", "device", "video", "artifact", "refined"]


@dataclass(frozen=True)
class ProvenanceInput:
    asset_kind: str
    asset_id: str
    revision: int
    content_hash: str
    semantic_fingerprint: str | None


@dataclass(frozen=True)
class Provenance:
    generator_id: str
    generator_version: str
    inputs: tuple[ProvenanceInput, ...] = ()
    config_digest: str | None = None
    metadata: dict[str, Any] | None = None


@dataclass(frozen=True)
class RevisionMeta:
    revision: int
    content_hash: str
    semantic_fingerprint: str | None
    gen_key: str
    schema_name: str
    schema_version: str
    status: str
    created_at: datetime


@dataclass(frozen=True)
class GraphProjectionRef:
    process_asset_id: str
    process_revision: int
    graph_content_hash: str
    graph_schema_version: str
    gen_key: str
    projection_generator_id: str
    projection_generator_version: str
    neo4j_import_status: str = "pending"


@dataclass(frozen=True)
class AssetEnvelope:
    kind: AssetKind
    asset_id: str
    revision: RevisionMeta
    payload: dict[str, Any]
    natural_keys: dict[str, str]
    provenance: Provenance
    graph_projections: tuple[GraphProjectionRef, ...] = ()

    def __post_init__(self) -> None:
        if self.kind in {"recipe", "process"} and not self.revision.semantic_fingerprint:
            raise ValueError(f"{self.kind}:{self.asset_id} 缺少 semantic_fingerprint")


@dataclass(frozen=True)
class AssetRef:
    kind: AssetKind
    asset_id: str
    revision: int
    content_hash: str
    semantic_fingerprint: str | None
