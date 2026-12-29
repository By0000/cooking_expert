from __future__ import annotations

from dataclasses import asdict
from typing import Any, TYPE_CHECKING

from cooking.domain.assets.envelope import AssetRef
from cooking.infra.canonical import make_gen_key

from .projector import GraphProjector

if TYPE_CHECKING:
    from cooking.infra.asset_store import AssetStore
    from .neo4j import Neo4jGraphStore


def _sources(store: AssetStore, recipe_id: str) -> tuple[dict[str, Any], AssetRef, list[AssetRef]]:
    existing = store.repository.latest_for_recipe(recipe_id)
    recipe = existing["recipe"]
    process = existing["process"]
    if recipe is None:
        raise KeyError(f"recipe not found: {recipe_id}")
    refs = [AssetRef(e.kind, e.asset_id, e.revision.revision, e.revision.content_hash, e.revision.semantic_fingerprint)
            for e in (recipe, process) if e is not None]
    return existing, refs[-1], refs


def project_recipe(store: AssetStore, recipe_id: str, *, sink: Neo4jGraphStore | None = None,
                   delete: bool = False) -> dict[str, Any]:
    if store.check(recipe_id).status == "legacy":
        return {"status": "legacy", "recipe_id": recipe_id, "nodes": [], "relationships": [],
                "message": "历史图谱保存在资产版本记录中；当前菜谱尚无有效标准工艺，未生成新版投影。",
                "legacy_assets": [v for v in store.asset_versions(recipe_id) if v["category"] in {"graph", "structured_graph"}]}
    existing, anchor, refs = _sources(store, recipe_id)
    source_assets = {ref.kind: asdict(ref) for ref in refs}
    if delete:
        document = {"recipe_id": recipe_id, "schema_version": "1", "operation": "delete",
                    "source_assets": source_assets, "nodes": [], "relationships": []}
    else:
        projection = GraphProjector().project(existing["recipe"].payload["canonical"],
                                              existing["process"].payload if existing["process"] else None,
                                              source_assets=source_assets)
        document = {**projection.to_dict(), "operation": "upsert"}
    key = make_gen_key("graph", refs, generator={"id": "recipe-graph-projector", "version": GraphProjector.version},
                       schema={"name": "recipe-graph", "version": "1"}, params={"operation": document["operation"]}, config_digest=None)
    ref = store.repository.put_projection(anchor, document, gen_key=key,
                                          generator={"id": "recipe-graph-projector", "version": GraphProjector.version})
    status = "pending"
    if sink is not None:
        try:
            if delete:
                sink.delete_recipe(recipe_id)
            else:
                sink.write(document)
        except Exception as exc:
            store.repository.mark_neo4j(ref, "failed")
            # Driver messages can contain connection information; persist only the error type.
            store.repository.record_attempt(key, "graph", False, type(exc).__name__)
            return {"status": "failed", "error_type": type(exc).__name__, "projection": document, "projection_ref": asdict(ref)}
        store.repository.mark_neo4j(ref, "imported")
        store.repository.record_attempt(key, "graph", True)
        status = "imported"
    return {"status": status, "projection": document, "projection_ref": {**asdict(ref), "neo4j_import_status": status}}


def query_recipe(store: AssetStore, recipe_id: str) -> dict[str, Any]:
    _, anchor, refs = _sources(store, recipe_id)
    document = store.repository.get_projection(anchor)
    if document is None:
        raise KeyError(f"no projection for current source assets: {recipe_id}; run graph project")
    document = dict(document)
    current = {ref.kind: asdict(ref) for ref in refs}
    document["stale"] = document["source_assets"] != current
    ref = store.repository.latest_projection(anchor)
    document["sync_status"] = ref.neo4j_import_status
    return document


def find_recipes(store: AssetStore, label: str, name: str) -> list[str]:
    if label not in {"Ingredient", "Action", "Tool", "StandardFunction"}:
        raise ValueError("unsupported search label")
    rows = store.repository.connection.execute("SELECT natural_keys FROM assets WHERE asset_kind='recipe'").fetchall()
    import json

    found = []
    for row in rows:
        keys = json.loads(row["natural_keys"])
        if keys.get("source_variant"):
            continue
        recipe_id = keys["recipe_id"]
        try:
            document = query_recipe(store, recipe_id)
        except KeyError:
            continue
        if document.get("operation") == "delete" or document["stale"]:
            continue
        field = "key" if label == "StandardFunction" else "name"
        if any(n["label"] == label and (n["key"] if field == "key" else n["properties"].get(field)) == name
               for n in document["nodes"]):
            found.append(recipe_id)
    return sorted(found)
