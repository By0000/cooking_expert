from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sqlite3
from pathlib import Path


def file_hash(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def inspect(root: Path) -> dict:
    db = root / "registry.sqlite3"
    if not db.exists() or not (root / "assets").exists(): raise SystemExit(f"source must contain registry.sqlite3 and assets: {root}")
    conn = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True); conn.row_factory = sqlite3.Row
    tables = [row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
    counts = {table: conn.execute(f'SELECT count(*) FROM "{table}"').fetchone()[0] for table in tables}
    blobs = [row[0] for row in conn.execute("SELECT blob_path FROM revisions UNION ALL SELECT blob_path FROM graph_projections")]
    result = {"root": str(root.resolve()), "database_sha256": file_hash(db), "database_bytes": db.stat().st_size,
              "tables": counts, "quick_check": conn.execute("PRAGMA quick_check").fetchone()[0],
              "foreign_key_errors": len(conn.execute("PRAGMA foreign_key_check").fetchall()),
              "registered_blobs": len(blobs), "missing_blobs": [path for path in blobs if not (root / "assets" / path).exists()],
              "asset_files": sum(1 for path in (root / "assets").rglob("*") if path.is_file()), "asset_hashes": {str(path.relative_to(root / "assets")): file_hash(path) for path in (root / "assets").rglob("*") if path.is_file()}}
    conn.close(); return result


def migrate(source: Path, target: Path) -> dict:
    if target.exists() and any(target.iterdir()): raise SystemExit(f"target must be empty: {target}")
    target.mkdir(parents=True, exist_ok=True); (target / "assets").mkdir()
    source_db = sqlite3.connect(f"file:{(source / 'registry.sqlite3').as_posix()}?mode=ro", uri=True)
    destination = sqlite3.connect(target / "registry.sqlite3"); source_db.backup(destination); destination.close(); source_db.close()
    shutil.copytree(source / "assets", target / "assets", dirs_exist_ok=True)
    source_info, target_info = inspect(source), inspect(target)
    return {"source": source_info, "target": target_info, "same_tables": source_info["tables"] == target_info["tables"]}


def main() -> None:
    parser = argparse.ArgumentParser(description="隔离数据迁移演练；默认不触碰正式库")
    parser.add_argument("--source", type=Path, required=True); parser.add_argument("--target", type=Path, required=True); parser.add_argument("--manifest", type=Path, required=True)
    args = parser.parse_args(); result = migrate(args.source.resolve(), args.target.resolve())
    args.manifest.parent.mkdir(parents=True, exist_ok=True); args.manifest.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if result["source"]["asset_hashes"] != result["target"]["asset_hashes"] or not result["same_tables"] or result["target"]["missing_blobs"] or result["target"]["quick_check"] != "ok" or result["target"]["foreign_key_errors"]: raise SystemExit("migration verification failed")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__": main()
