"""Read-only selection and export of authoritative graph JSON assets."""
from __future__ import annotations

import base64
import hashlib
import json

from .legacy_json import to_legacy_graph_json, validate_legacy_graph_json, historical_graph_warnings, historical_graph_tolerances
from .store import valid_graph_file, GraphFileError


class GraphJSONError(ValueError):
    def __init__(self, code: str, message: str, errors: list[str] | None = None):
        self.code, self.message, self.errors = code, message, errors or []
        super().__init__(message)


def authoritative_legacy_graph(store, recipe_id: str) -> dict | None:
    candidates = []
    for version in store.asset_versions(recipe_id):
        if version["category"] != "structured_graph" or version["status"] != "legacy":
            continue
        envelope = store.repository.get(version["kind"], version["asset_id"], version["revision"])
        payload = envelope.payload
        metadata = version.get("provenance", {}).get("metadata", {})
        source = version.get("provenance", {}).get("source") or payload.get("source") or metadata
        path = str(source.get("path", "")).replace("\\", "/")
        priority = next((i for i, part in enumerate(("/graph_data/json/", "/Auto_Recipe/data/output/", "/graph_data/examples/", "CulinaryMaster/src/mock/pipeline/")) if part in "/" + path), 4)
        raw = payload.get("original_file_base64")
        raw_bytes = b""
        try:
            raw_bytes = base64.b64decode(raw, validate=True) if raw is not None else json.dumps(payload.get("payload", payload), ensure_ascii=False, sort_keys=True).encode("utf-8")
            document = json.loads(raw_bytes.decode("utf-8-sig"))
            error = None
        except (ValueError, UnicodeError, TypeError):
            document, error = None, "权威历史图谱文件无法解码为有效 JSON"
        digest = hashlib.sha256(raw_bytes).hexdigest()
        candidates.append(((priority, digest, version["asset_id"], -version["revision"]),
                           {"asset_id": version["asset_id"], "revision": version["revision"], "path": path, "document": document, "decode_error": error}))
    return min(candidates, key=lambda item: item[0])[1] if candidates else None


def recipe_graph_json(store, recipe_id: str, *, for_render: bool = False) -> dict:
    recipe = store.repository.latest_for_recipe(recipe_id)["recipe"]
    if recipe is None:
        raise KeyError(recipe_id)
    historical = recipe.revision.status == "legacy"
    graph_asset = None
    if historical:
        source = authoritative_legacy_graph(store, recipe_id)
        if source is None:
            raise GraphJSONError("graph_json_missing", "该历史菜谱没有可查询的权威图谱 JSON")
        document = source["document"]
        if source.get("decode_error") or not isinstance(document, dict):
            raise GraphJSONError("legacy_graph_invalid", "权威历史图谱文件无法解码为有效对象")
    else:
        try:
            saved = valid_graph_file(store.repository, recipe_id)
            if saved is not None:
                document = saved.payload
                graph_asset = {'asset_id': saved.asset_id, 'revision': saved.revision.revision}
            else:
                canonical = recipe.payload.get("canonical")
                if not recipe.payload.get("graph_json") and not canonical:
                    raise GraphJSONError("graph_json_missing", "该菜谱没有已保存图谱 JSON 或可导出的标准菜谱")
                document = recipe.payload.get("graph_json") or to_legacy_graph_json(canonical)
        except GraphFileError as exc:
            raise GraphJSONError('graph_json_invalid', str(exc), exc.errors) from exc
        source = {"path": None}
    # Every persisted asset uses the read profile, including valid historical imports.
    errors = validate_legacy_graph_json(document, historical=True)
    dish = document.get("dish") if isinstance(document, dict) else None
    if not isinstance(dish, dict) or dish.get("dish_id") != recipe_id:
        errors.append("dish.dish_id: 图谱归属与查询菜谱不一致")
    if errors:
        raise GraphJSONError("legacy_graph_invalid" if historical else "graph_json_invalid",
                             "图谱不符合旧版契约，未生成分层图；请查看具体问题或下载历史原文", errors)
    return {"document": document, "source": "legacy" if historical else "compiled", "source_path": source["path"], "graph_asset": graph_asset,
            "warnings": historical_graph_warnings(document), "validation_errors": errors,
            "profile": "historical", "tolerances": historical_graph_tolerances(document)}
