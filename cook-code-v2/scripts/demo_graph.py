"""Persist a real Compiler artifact, then project/query it without an LLM or Neo4j."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from cooking.cdm.types import Provenance
from cooking.compiler.canonicalize import to_canonical
from cooking.compiler.pipeline import CompileResult
from cooking.graph.service import find_recipes, project_recipe, query_recipe
from cooking.infra.asset_store import AssetStore
from cooking.infra.registry import SQLiteAssetRepository


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("compiler_json", type=Path)
    parser.add_argument("--root", type=Path, default=Path("var/graph-demo"))
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    source = args.compiler_json.read_bytes()
    canonical = to_canonical(json.loads(source), Provenance("demo/compiler-artifact", [], "sha256:" + hashlib.sha256(source).hexdigest()))
    compiled = CompileResult("ok", "complete", canonical=canonical)
    database, blobs = args.root / "registry.sqlite3", args.root / "assets"
    with SQLiteAssetRepository(database, blobs) as repository:
        store = AssetStore(repository)
        store.save_compile_result(compiled)
        first = project_recipe(store, canonical.recipe_id)
        second = project_recipe(store, canonical.recipe_id)
        assert first["projection_ref"]["graph_content_hash"] == second["projection_ref"]["graph_content_hash"]
        if args.output:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(json.dumps(first["projection"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with SQLiteAssetRepository(database, blobs) as repository:
        store = AssetStore(repository)
        document = query_recipe(store, canonical.recipe_id)
        ingredient = canonical.ingredients[0].name
        print(json.dumps({"recipe_id": canonical.recipe_id, "source": str(args.compiler_json),
                          "steps": sum(n["label"] == "Hyperedge" for n in document["nodes"]),
                          "nodes": len(document["nodes"]), "relationships": len(document["relationships"]),
                          "repeat_projection": "same_hash", "sync_status": document["sync_status"],
                          "ingredient_query": {ingredient: find_recipes(store, "Ingredient", ingredient)},
                          "neo4j": "NOT VERIFIED (offline demo)"}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
