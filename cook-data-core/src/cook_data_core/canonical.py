from __future__ import annotations

import hashlib
import json
import re
from copy import deepcopy
from typing import Any

from .models import AssetRef

# These three environment fields are shared with the frozen Golden Master rules.
ENV_WHITELIST = {
    "source_graph_ref": "<frozen-graph-name>",
    "absolute_path": "<path>",
    "generated_at": "<generated-at>",
    "job_id": "<job-id>",
    "run_id": "<run-id>",
}

SEMANTIC_EXCLUDED = {
    "recipe": frozenset({"recipe_name", "dish_id", "source", "source_ref", "device_profile", "created_at", "updated_at"}),
    "process": frozenset({"dish_id", "recipe_name", "source_graph_ref"}),
    "video": frozenset(),
    "artifact": frozenset(),
    "device": frozenset(),
}

_ABSOLUTE_PATH = re.compile(r"(?<![A-Za-z0-9])(?:[A-Za-z]:[\\/]|/)(?:[^\s\"'<>|]+)")
_SOURCE_GRAPH_NAME = re.compile(r"(?i)^dish_.+_graph\.json$")


def _canonical_value(value: Any, *, parent_key: str | None = None) -> Any:
    if isinstance(value, dict):
        result = {}
        for key in sorted(value):
            item = value[key]
            if key in {"generated_at", "job_id", "run_id"}:
                item = ENV_WHITELIST[key]
            elif key == "source_graph_ref" and isinstance(item, str) and _SOURCE_GRAPH_NAME.match(item):
                item = ENV_WHITELIST[key]
            result[key] = _canonical_value(item, parent_key=key)
        return result
    if isinstance(value, list):
        items = [_canonical_value(item) for item in value]
        if parent_key in {"tags", "ingredients"}:
            return sorted(items, key=lambda item: json.dumps(item, ensure_ascii=False, sort_keys=True, separators=(",", ":")))
        return items
    if isinstance(value, str):
        return _ABSOLUTE_PATH.sub(ENV_WHITELIST["absolute_path"], value)
    return value


def canonicalize(obj: Any) -> bytes:
    """Apply the shared GM/asset canonical rules and return stable UTF-8 JSON."""
    normalized = _canonical_value(deepcopy(obj))
    return json.dumps(normalized, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")


def content_hash(obj: Any) -> str:
    return "sha256:" + hashlib.sha256(canonicalize(obj)).hexdigest()


def effective_fingerprint(ref: AssetRef) -> str:
    value = ref.semantic_fingerprint if ref.kind in {"recipe", "process"} else ref.content_hash
    if not value:
        raise ValueError(f"{ref.kind}:{ref.asset_id} 缺少有效指纹")
    return value


def semantic_fingerprint(obj: Any, schema: str) -> str:
    """Hash all schema fields except the single frozen, exclusion-based list."""
    try:
        excluded = SEMANTIC_EXCLUDED[schema]
    except KeyError as exc:
        raise ValueError(f"unsupported semantic schema: {schema}") from exc
    if schema in {"video", "artifact", "device"}:
        raise ValueError(f"{schema} does not define a semantic fingerprint")
    semantic = {key: value for key, value in obj.items() if key not in excluded}
    return "sha256:" + hashlib.sha256(canonicalize(semantic)).hexdigest()


def make_gen_key(stage: str, input_refs: list[AssetRef], *, generator: dict[str, str],
                 schema: dict[str, str], params: dict[str, Any], config_digest: str | None) -> str:
    inputs = [{"kind": ref.kind, "asset_id": ref.asset_id, "effective_fingerprint": effective_fingerprint(ref)} for ref in input_refs]
    inputs.sort(key=lambda item: (item["kind"], item["asset_id"]))
    material = {"stage": stage, "inputs": inputs, "generator": {"id": generator["id"], "version": generator["version"]},
                "schema": {"name": schema["name"], "version": schema["version"]},
                "params": dict(sorted(params.items())), "config_digest": config_digest}
    return content_hash(material)


def make_gen_key(
    stage: str,
    input_refs: list[AssetRef],
    *,
    generator: dict[str, str],
    schema: dict[str, str],
    params: dict[str, Any],
    config_digest: str | None,
) -> str:
    """Build a deterministic generation identity from frozen upstream identities."""
    inputs = [
        {"kind": ref.kind, "asset_id": ref.asset_id, "effective_fingerprint": effective_fingerprint(ref)}
        for ref in input_refs
    ]
    inputs.sort(key=lambda item: (item["kind"], item["asset_id"]))
    material = {
        "stage": stage,
        "inputs": inputs,
        "generator": {"id": generator["id"], "version": generator["version"]},
        "schema": {"name": schema["name"], "version": schema["version"]},
        "params": dict(sorted(params.items())),
        "config_digest": config_digest,
    }
    return "sha256:" + hashlib.sha256(canonicalize(material)).hexdigest()
