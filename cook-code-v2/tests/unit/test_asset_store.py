from __future__ import annotations

import json
from pathlib import Path

from cooking.cdm.types import Provenance
from cooking.compiler.canonicalize import to_canonical
from cooking.compiler.pipeline import CompileResult
from cooking.infra.asset_store import AssetStore
from cooking.infra.registry import SQLiteAssetRepository


def _result() -> CompileResult:
    from legacy_graph_helpers import contract_sample
    source = contract_sample()
    canonical = to_canonical(source, Provenance("test", [], "sha256:source"))
    return CompileResult("ok", "complete", canonical=canonical, final_json=source)


def test_store_persists_reopens_and_hits(tmp_path: Path) -> None:
    result = _result()
    with SQLiteAssetRepository(tmp_path / "registry.sqlite3", tmp_path / "assets") as registry:
        store = AssetStore(registry)
        assert store.save_compile_result(result).status == "MISS"
        assert store.check(result.canonical.recipe_id).status == "HIT"
        assert store.get_layers(result.canonical.recipe_id)["canonical"] is not None
    with SQLiteAssetRepository(tmp_path / "registry.sqlite3", tmp_path / "assets") as registry:
        store = AssetStore(registry)
        assert store.check(result.canonical.recipe_id).status == "HIT"
        assert store.get_layers(result.canonical.recipe_id)["process"]["schema_version"] == "V1.2"
