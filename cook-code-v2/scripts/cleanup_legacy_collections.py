"""Remove only the verified V2-16 import batch. Defaults to read-only inspection."""
import argparse
from collections import Counter
from contextlib import closing
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
import sqlite3

ROOT = Path(__file__).resolve().parents[1] / "var/graph-demo"
PREFIX = "菜谱执行函数整理/"
KEEP = PREFIX + "前端导入/"
EXPECTED = {PREFIX + name + ".json": count for name, count in [
    ("机械臂函数执行_30道", 30), ("机械臂函数执行_30道_mapper生成", 30),
    ("机械臂执行函数整理_30道", 30), ("机械臂菜谱文件_30道", 30),
    ("美的函数执行_17道.bak", 17), ("美的函数执行_17道", 17), ("美的菜谱文件_17道", 17)
]}
TARGET = """
SELECT asset_id, revision, gen_key, blob_path, bytes,
       json_extract(provenance,'$.metadata.path') AS source
FROM revisions JOIN assets USING(asset_id)
WHERE asset_kind='artifact' AND status='legacy'
AND json_extract(provenance,'$.generator_id')='legacy-import'
AND json_extract(provenance,'$.metadata.path') LIKE ?
AND json_extract(provenance,'$.metadata.path') NOT LIKE ?
"""


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def inventory(root):
    return {p.relative_to(root).as_posix(): digest(p) for p in root.rglob("*") if p.is_file()}


def readonly(path):
    return sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)


def verify(db):
    require(db.execute("PRAGMA integrity_check").fetchall() == [("ok",)], "integrity_check")
    require(not db.execute("PRAGMA foreign_key_check").fetchall(), "foreign_key_check")
    require(not db.execute("""SELECT 1 FROM generations g LEFT JOIN revisions r
        USING(asset_id,revision) WHERE r.asset_id IS NULL""").fetchone(), "dangling generation")


def snapshot(db, path, files):
    counts = dict(db.execute("""SELECT asset_kind || '/' || status, count(*)
        FROM revisions JOIN assets USING(asset_id) GROUP BY asset_kind,status"""))
    for table in ("assets", "revisions", "generations"):
        counts[table] = db.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
    counts["frontend"] = db.execute("""SELECT count(*) FROM revisions JOIN assets USING(asset_id)
        WHERE asset_kind='artifact' AND status='legacy'
        AND json_extract(provenance,'$.metadata.path') LIKE ?""", (KEEP + "%",)).fetchone()[0]
    return dict(counts=counts, database=digest(path), files=len(files),
                blobs=hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest())


def scan(db, root, files):
    rows = db.execute(TARGET, (PREFIX + "%", KEEP + "%")).fetchall()
    ids = {r[0] for r in rows}
    keys = {r[2] for r in rows}
    paths = {Path(r[3]).as_posix() for r in rows}
    sources = Counter(r[5] for r in rows)
    refs = {}
    for table, in db.execute("SELECT name FROM sqlite_master WHERE type='table'"):
        if table in ("assets", "revisions", "generations"):
            continue
        # Include references embedded in task, review and event JSON.
        quoted = table.replace('"', '""')
        refs[table] = sum(any(key in str(row) for key in ids | keys)
                          for row in db.execute(f'SELECT * FROM "{quoted}"'))
    generations = [g for g in db.execute("SELECT * FROM generations") if g[0] in keys or g[1] in ids]
    report = dict(assets=len(ids), revisions=len(rows), blobs=len(paths), bytes=sum(r[4] for r in rows),
                  generations=len(generations), sources=sources, references=refs)
    print(json.dumps(report, ensure_ascii=False), flush=True)
    require((len(ids), len(rows), len(paths), len(generations)) == (171, 171, 171, 126),
            "Unexpected batch size")
    require(sources == EXPECTED and report["bytes"] == 21416671, "Unexpected sources or sizes")
    require(not any(refs.values()), "Referenced batch")
    require(all(g[1] in ids for g in generations), "Shared generation")
    for aid, key, blob in db.execute("SELECT asset_id,gen_key,blob_path FROM revisions"):
        if aid not in ids:
            require(key not in keys and Path(blob).as_posix() not in paths, "Shared blob or key")
    for blob, in db.execute("SELECT blob_path FROM graph_projections"):
        require(Path(blob).as_posix() not in paths, "Shared projection")
    for aid, rev, _, blob, size, source in rows:
        path = root / blob
        require(path.resolve(strict=True) == path and path.is_relative_to(root)
                and path.relative_to(root).as_posix() in files and path.stat().st_size == size,
                "Unsafe or missing blob")
        data = json.loads(path.read_bytes())
        require(data["source"]["path"] == source and data["status"] == "legacy", "Wrong archive")
    return report, rows, {name: files[name] for name in sorted(paths)}


def run(args):
    path, root = args.registry.resolve(strict=True), args.assets.resolve(strict=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    backup = (args.backup_dir or path.parent / "backups" / ("cleanup-legacy-collections-" + stamp)).resolve()
    require(not backup.is_relative_to(root), "Backup inside asset store")
    with closing(readonly(path)) as source:
        source.execute("BEGIN")
        verify(source)
        files = inventory(root)
        before = snapshot(source, path, files)
        print(before)
        report, rows, blobs = scan(source, root, files)
        if not args.apply:
            return
        backup.mkdir(parents=True)
        print("Backup:", backup, flush=True)
        saved = backup / "registry.sqlite3"
        with closing(sqlite3.connect(saved)) as dest:
            source.backup(dest)
            verify(dest)
        for name in blobs:
            target = backup / "assets" / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(root / name, target)
        require(inventory(backup / "assets") == blobs, "Backup hash mismatch")
        manifest = dict(before=before, target=report, rows=rows, blobs=blobs, backup_sha256=digest(saved))
        (backup / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf8")

    with closing(sqlite3.connect(path.as_uri() + "?mode=rw", uri=True)) as db:
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("ATTACH DATABASE ? AS original", (saved.as_uri() + "?mode=ro",))
        with db:
            db.execute("BEGIN IMMEDIATE")
            require(inventory(root) == files, "Assets changed during backup")
            for table in ("assets", "revisions", "generations"):
                for left, right in (("main", "original"), ("original", "main")):
                    require(not db.execute(f"SELECT * FROM {left}.{table} EXCEPT SELECT * FROM {right}.{table}").fetchone(),
                            "Registry changed or incomplete backup")
            require(scan(db, root, files)[1] == rows, "Target changed")
            db.execute("CREATE TEMP TABLE batch(id TEXT PRIMARY KEY, k TEXT)")
            db.executemany("INSERT INTO batch VALUES (?,?)", [(r[0], r[2]) for r in rows])
            for table, count in (("generations", 126), ("revisions", 171), ("assets", 171)):
                clause = "asset_id IN (SELECT id FROM batch)"
                if table == "generations":
                    clause += " OR gen_key IN (SELECT k FROM batch)"
                changed = db.execute(f"DELETE FROM main.{table} WHERE {clause}").rowcount
                require(changed == count, "Unexpected deletion count")
            require(db.total_changes == 171 + 126 + 342, "Unexpected indirect changes")
            verify(db)
            require(not db.execute(TARGET, (PREFIX + "%", KEEP + "%")).fetchone(), "Remaining target")
        for name, expected in blobs.items():
            blob = root / name
            require(blob.resolve(strict=True) == blob and digest(blob) == expected, "Blob changed")
            blob.unlink()
            parent = blob.parent
            while parent != root and not any(parent.iterdir()):
                parent.rmdir()
                parent = parent.parent
        remaining = inventory(root)
        require(remaining == {k: v for k, v in files.items() if k not in blobs}, "Remaining files mismatch")
        after = snapshot(db, path, remaining)
        (backup / "after.json").write_text(json.dumps(after, indent=2), encoding="utf8")
        print(after)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true")
    mode.add_argument("--apply", action="store_true")
    parser.add_argument("--registry", type=Path, default=ROOT / "registry.sqlite3")
    parser.add_argument("--assets", type=Path, default=ROOT / "assets")
    parser.add_argument("--backup-dir", type=Path)
    run(parser.parse_args())
