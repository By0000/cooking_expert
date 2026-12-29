"""Append tagged BTBU revisions. Default mode never opens the registry for writing."""
import argparse
from contextlib import closing
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sqlite3
import sys

ROOT = Path(__file__).resolve().parent.parent
if __package__ in (None, ""):
    sys.path.insert(0, str(ROOT / "src"))

from cooking.devices.identity import identity_tag
from cooking.devices.service import build_execution
from cooking.devices.schemas import validate_btbu_execution
from cooking.infra.asset_store import AssetStore
from cooking.infra.registry import SQLiteAssetRepository

DATA = ROOT / "var/graph-demo"
ROBOT = "btbu_robot"


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def save(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf8")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify(db):
    require(db.execute("PRAGMA integrity_check").fetchone()[0] == "ok", "integrity_check")
    require(not db.execute("PRAGMA foreign_key_check").fetchall(), "foreign_key_check")


def summary(db, path, root):
    files = {p.relative_to(root).as_posix(): sha(p) for p in root.rglob("*") if p.is_file()}
    counts = {t: db.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
              for t in ("assets", "revisions", "generations", "edges", "graph_projections")}
    return dict(database=sha(path), counts=counts, files=len(files),
                digest=hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest())


def inspect(db, root, expected):
    groups = {}
    for aid, rid, rev, status, eligible, blob, prov in db.execute("""
        SELECT asset_id,json_extract(natural_keys,'$.recipe_id'),revision,status,hit_eligible,blob_path,
               json_extract(provenance,'$.generator_version')
        FROM assets JOIN revisions USING(asset_id)
        WHERE asset_kind='artifact' AND json_extract(natural_keys,'$.device_id')='btbu_robot'
        ORDER BY asset_id,revision"""):
        envelope = json.loads((root / blob).read_bytes())
        body = envelope["payload"]
        entry = dict(revision=rev, status=status, eligible=eligible, generator=prov,
                     schema=envelope["schema_version"], fields=sorted(body), tag=body.get("tag"),
                     calls=len(body.get("execution", body).get("calls", [])),
                     verdict=body.get("audit", {}).get("verdict"))
        groups.setdefault(aid, (rid, []))[1].append(entry)
    plan = []
    for aid, (rid, history) in groups.items():
        last = history[-1]
        if last["status"] != "valid":
            continue
        require(aid == f"artifact:{rid}:{ROBOT}", aid)
        tag = identity_tag(rid)
        for kind in ("recipe", "process"):
            row = db.execute("SELECT status,blob_path FROM revisions WHERE asset_id=? ORDER BY revision DESC LIMIT 1",
                             (f"{kind}:{rid}",)).fetchone()
            require(row and row[0] == "valid" and (root / row[1]).is_file(), f"{rid}: missing {kind}")
        valid = [r["revision"] for r in history if r["status"] == "valid"]
        done = (last["schema"], last["generator"], last["tag"], len(valid)) == ("1.1", "2.1", tag, 1)
        plan.append(dict(recipe=rid, asset=aid, tag=tag, history=history, valid=valid,
                         action="skip(already_tagged)" if done else "regenerate"))
    require(len(plan) == expected, f"unexpected BTBU count: {len(plan)}")
    if expected == 29:
        midea = db.execute("""SELECT count(*), count(distinct asset_id) FROM assets JOIN revisions USING(asset_id)
            WHERE asset_kind='artifact' AND json_extract(natural_keys,'$.device_id')='midea_steam_roast'
            AND status='valid'""").fetchone()
        require(tuple(midea) == (20, 20), "unexpected Midea inventory")
        if all(len(p["history"]) <= 2 and not p["history"][-1]["tag"] for p in plan):
            require(sum(len(p["valid"]) for p in plan) == 30 and
                    [p["recipe"] for p in plan if len(p["valid"]) > 1] == ["dish_黑木耳炒山药"],
                    "unexpected initial revisions")
    return plan


def regenerate(path, root, *, apply=False, backup=None, expected=29):
    path, root = path.resolve(strict=True), root.resolve(strict=True)
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        db.execute("BEGIN")
        verify(db)
        plan = inspect(db, root, expected)
        report = dict(before=summary(db, path, root), plan=plan)
        print(len(plan), json.dumps(plan, ensure_ascii=False), flush=True)
        todo = [p for p in plan if p["action"] == "regenerate"]
        if not apply or not todo:
            return report
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        backup = backup or path.parent / "backups" / ("btbu-tag-regen-" + stamp)
        require(not backup.resolve().is_relative_to(root), "backup inside assets")
        backup.mkdir(parents=True)
        saved = backup / "registry.sqlite3"
        with closing(sqlite3.connect(saved)) as dest:
            db.backup(dest)
            verify(dest)
            require(inspect(dest, root, expected) == plan, "backup mismatch")
        report.update(utc=stamp, backup=str(backup), backup_sha256=sha(saved))
        save(backup / "manifest.json", report)
        print("Backup", backup, flush=True)
    created = []
    rid = None
    with SQLiteAssetRepository(path, root) as repo:
        db = repo.connection
        try:
            with repo.atomic():
                require(inspect(db, root, expected) == plan and summary(db, path, root) == report["before"],
                        "store changed since backup")
                for item in todo:
                    rid, aid = item["recipe"], item["asset"]
                    rev = item["history"][-1]["revision"] + 1
                    target = root / "artifact" / aid.replace(":", "_") / f"r{rev}.json"
                    require(target.resolve() == target and not target.exists() and not target.with_suffix(".tmp").exists(),
                            f"{rid}: unsafe output")
                    created.extend([target, target.with_suffix(".tmp")])
                    current = repo.latest_for_recipe(rid)
                    ref = repo.revisions("recipe", current["recipe"].asset_id)[-1]
                    result = build_execution(AssetStore(repo), current["process"].payload, recipe_ref=ref,
                                             device_id=ROBOT, record_edge=False)
                    require(result.status == "MISS" and result.artifact.asset_id == aid and
                            result.artifact.revision == rev, f"{rid}: unexpected result")
                    body = repo.get("artifact", aid, rev).payload["payload"]
                    validate_btbu_execution(body)
                    require(body["tag"] == item["tag"], rid)
                final = inspect(db, root, expected)
                for row in final:
                    require(row["action"].startswith("skip") and all(
                        r["status"] == "legacy" and not r["eligible"] for r in row["history"][:-1]),
                        row["recipe"])
                verify(db)
                counts = summary(db, path, root)["counts"]
                for table, n in report["before"]["counts"].items():
                    require(counts[table] == n + (len(todo) if table in ("generations", "revisions") else 0), table)
        except BaseException as exc:
            save(backup / "failure.json", dict(recipe=rid, error=str(exc),
                 uncommitted_files=[str(p) for p in created if p.exists()]))
            raise
        report.update(after=summary(db, path, root), final=final)
        save(backup / "after.json", report)
        return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--apply", action="store_true")
    mode.add_argument("--dry-run", action="store_true")
    parser.add_argument("--registry", type=Path, default=DATA / "registry.sqlite3")
    parser.add_argument("--assets", type=Path, default=DATA / "assets")
    parser.add_argument("--backup-dir", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.output:
        require(not args.output.resolve().is_relative_to(args.assets.resolve())
                and args.output.resolve() != args.registry.resolve(), "unsafe report path")
    result = regenerate(args.registry, args.assets, apply=args.apply, backup=args.backup_dir)
    if args.output:
        save(args.output, result)
    print(result.get("after", result["before"]))
