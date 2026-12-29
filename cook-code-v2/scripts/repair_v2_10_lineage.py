"""Idempotent metadata-only repair; preserve all revisions, blobs and generations."""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sqlite3

from cooking.domain.assets.envelope import AssetRef
from cooking.infra.canonical import make_gen_key
from cooking.infra.legacy_migration import backup_store
from cooking.infra.registry.sqlite import SQLiteAssetRepository

CONFLICT = "recipe:legacy:c070d0f70cc04853f27439db8b47a0cace22d2649cc7f3f43e441845d56c81db"


def snapshot(connection):
    return {table: [dict(r) for r in connection.execute(f"SELECT * FROM {table}")]
            for table in ("assets", "revisions", "edges", "generations", "graph_projections")}


def repair(root: Path):
    database, blobs = root / "var/graph-demo/registry.sqlite3", root / "var/graph-demo/assets"
    original = root / "var/backups/v2-10-20261216-190408-416275"
    log_root = root / "var/remediation" / datetime.now().strftime("v2-10-%Y%m%d-%H%M%S-%f")
    # Verify the original backup really belongs to these assets before any write.
    with sqlite3.connect(f"file:{(original / 'registry.sqlite3').as_posix()}?mode=ro", uri=True) as old:
        for asset_id, revision, relative in old.execute("SELECT asset_id,revision,blob_path FROM revisions"):
            if (original / "assets" / relative).read_bytes() != (blobs / relative).read_bytes():
                raise ValueError(f"original backup does not match current blob: {asset_id}:{revision}")
    backup_store(database, blobs, log_root / "backup")
    repo = SQLiteAssetRepository(database, blobs)
    c = repo.connection
    before = snapshot(c)
    hashes = {r["blob_path"]: hashlib.sha256((blobs / r["blob_path"]).read_bytes()).hexdigest() for r in before["revisions"]}
    (log_root / "before.json").write_text(json.dumps(before, ensure_ascii=False, indent=2), encoding="utf-8")
    expected = []
    for row in c.execute("SELECT a.asset_id,r.revision FROM assets a JOIN revisions r USING(asset_id) WHERE a.asset_kind='artifact' AND r.status='valid'"):
        artifact = repo.get("artifact", row["asset_id"], row["revision"])
        rid = artifact.natural_keys["recipe_id"]
        recipe, process = (repo.latest_for_recipe(rid)[k] for k in ("recipe", "process"))
        if recipe is None or process is None:
            raise ValueError(f"no explicit persisted sources: {artifact.asset_id}")
        refs = [AssetRef(e.kind, e.asset_id, e.revision.revision, e.revision.content_hash, e.revision.semantic_fingerprint) for e in (recipe, process)]
        # Exact generation-key proof, not a name or merely the current Recipe ID.
        prov = artifact.provenance
        output = "btbu" if artifact.natural_keys["device_id"] == "btbu_robot" else "midea"
        key = make_gen_key("artifact", refs, generator={"id": f"device-adapter:{output}", "version": prov.generator_version},
                           schema={"name": f"{output}-execution", "version": "1.0"}, params={}, config_digest=prov.config_digest)
        if key != artifact.revision.gen_key:
            raise ValueError(f"generation-key lineage is not proven: {artifact.asset_id}")
        expected.append((process.asset_id, process.revision.revision, artifact.asset_id, artifact.revision.revision))
    try:
        with c:
            c.execute("UPDATE revisions SET status='legacy',hit_eligible=0 WHERE asset_id=?", (CONFLICT,))
            c.execute("DELETE FROM edges WHERE src_asset_id=? AND edge_kind='recipe_to_process'", (CONFLICT,))
            for src, sr, dst, dr in expected:
                c.execute("DELETE FROM edges WHERE dst_asset_id=? AND dst_revision=? AND edge_kind='process_to_artifact' AND (src_asset_id<>? OR src_revision<>?)", (dst, dr, src, sr))
                c.execute("INSERT OR IGNORE INTO edges VALUES(?,?,?,?,?,?)", (src, sr, dst, dr, "process_to_artifact", datetime.now(timezone.utc).isoformat()))
        after = snapshot(c)
        for r in after["revisions"]:
            assert hashlib.sha256((blobs / r["blob_path"]).read_bytes()).hexdigest() == hashes[r["blob_path"]]
        assert before["assets"] == after["assets"] and before["generations"] == after["generations"]
        for prior, current in zip(before["revisions"], after["revisions"]):
            excluded = {"status", "hit_eligible"} if prior["asset_id"] == CONFLICT else set()
            assert {k:v for k,v in prior.items() if k not in excluded} == {k:v for k,v in current.items() if k not in excluded}
        summary = {"status": "complete", "original_backup_verified": str(original), "repair_backup": str(log_root / "backup"),
                   "before_edges": len(before["edges"]), "after_edges": len(after["edges"]),
                   "before_process_to_artifact": sum(e["edge_kind"] == "process_to_artifact" for e in before["edges"]),
                   "after_process_to_artifact": sum(e["edge_kind"] == "process_to_artifact" for e in after["edges"]),
                   "execution_sources_proven": len(expected), "blobs_unchanged": True, "generations_unchanged": True,
                   "conflict": dict(c.execute("SELECT asset_id,revision,status,hit_eligible FROM revisions WHERE asset_id=?", (CONFLICT,)).fetchone())}
        (log_root / "after.json").write_text(json.dumps(after, ensure_ascii=False, indent=2), encoding="utf-8")
        (log_root / "result.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
        return summary
    finally:
        repo.close()


if __name__ == "__main__":
    print(json.dumps(repair(Path(__file__).resolve().parents[1]), ensure_ascii=False, indent=2))
