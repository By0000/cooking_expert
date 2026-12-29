"""Generate only the approved OpenFire sample. Default: read-only preflight."""
import argparse
from contextlib import closing
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sqlite3
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'src'))

from cooking.devices.openfire import translate
from cooking.devices.schemas import validate_openfire_execution
from cooking.devices.service import build_execution
from cooking.infra.asset_store import AssetStore
from cooking.infra.registry import SQLiteAssetRepository

RID = 'dish_冬笋炒肉丝'
DEVICE = 'openfire_household'
AID = f'artifact:{RID}:{DEVICE}'
DATA = ROOT / 'var/graph-demo'
BASE_COUNTS = dict(assets=1450, revisions=1480, generations=1271, edges=98, graph_projections=49)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf8')


def verify(db):
    require(db.execute('PRAGMA integrity_check').fetchone()[0] == 'ok', 'integrity_check failed')
    require(not db.execute('PRAGMA foreign_key_check').fetchall(), 'foreign_key_check failed')


def snapshot(db, root):
    tables = [r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]
    rows = {t: sorted([list(r) for r in db.execute(f'SELECT * FROM "{t}"')], key=lambda r: json.dumps(r, ensure_ascii=False)) for t in tables}
    files = {p.relative_to(root).as_posix(): sha(p) for p in root.rglob('*') if p.is_file()}
    return dict(counts={t: len(rows[t]) for t in BASE_COUNTS}, files=files, rows=rows)


def preflight(repo):
    store = AssetStore(repo)
    decision = store.check(RID)
    require(decision.status == 'HIT', 'sample requires current valid recipe/process (HIT)')
    current = repo.latest_for_recipe(RID)
    require(all(current[k] and current[k].revision.status == 'valid' for k in ('recipe', 'process')), 'invalid sample')
    payload = translate(current['process'].payload)
    validate_openfire_execution(payload)
    return decision, current['process'].payload, payload


def generate(path, root, *, apply=False, backup=None):
    path, root = path.resolve(strict=True), root.resolve(strict=True)
    with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)) as db:
        db.row_factory = sqlite3.Row
        db.execute('BEGIN')
        verify(db)
        # Attach the read-only connection without invoking the repository's DDL initializer.
        repo = SQLiteAssetRepository.__new__(SQLiteAssetRepository)
        repo.connection, repo.database, repo.blob_root, repo._atomic_depth = db, path, root, 0
        before = snapshot(db, root)
        existing = db.execute("SELECT revision FROM revisions WHERE asset_id=? AND status='valid'", (AID,)).fetchone()
        if existing:
            return dict(status='already_exists', asset_id=AID, revision=existing[0], counts=before['counts'], files=len(before['files']))
        decision, process, payload = preflight(repo)
        report = dict(status='dry_run', recipe_id=RID, device_id=DEVICE, before=before,
                      validation=payload['validation'], steps=len(payload['cooking_workflow']), warnings=payload['warnings'])
        if not apply:
            return report
        require(before['counts'] == BASE_COUNTS and len(before['files']) == 1529, 'production baseline differs; no write')
        require(not db.execute('SELECT 1 FROM assets WHERE asset_id=?', (AID,)).fetchone(), 'sample history already exists; refusing overwrite')
        stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
        backup = (backup or path.parent / 'backups' / ('openfire-sample-' + stamp)).resolve()
        require(not backup.is_relative_to(root), 'backup must be outside asset directory')
        backup.mkdir(parents=True, exist_ok=False)
        saved = backup / 'registry.sqlite3'
        with closing(sqlite3.connect(saved)) as dest:
            db.backup(dest)
            verify(dest)
            require(snapshot(dest, root) == before, 'backup mismatch')
        report.update(backup=str(backup), backup_sha256=sha(saved), database_before=sha(path))
        save(backup / 'manifest.json', report)
    target = root / 'artifact' / AID.replace(':', '_') / 'r1.json'
    temporary = target.with_suffix('.tmp')
    require(not target.exists() and not temporary.exists(), 'output already exists')
    try:
        with SQLiteAssetRepository(path, root) as repo:
            with repo.atomic():
                require(snapshot(repo.connection, root) == before, 'store changed after backup')
                decision, process, _ = preflight(repo)
                result = build_execution(AssetStore(repo), process, recipe_ref=decision.recipe, device_id=DEVICE)
                require(result.status == 'MISS' and result.artifact.asset_id == AID and result.artifact.revision == 1, 'unexpected generated identity')
                body = repo.get('artifact', AID, 1).payload['payload']
                validate_openfire_execution(body)
                require(body['device_type'] == 'openfire' and 'tag' not in body, 'invalid payload')
                verify(repo.connection)
                after = snapshot(repo.connection, root)
                expected = {t: n + (0 if t == 'graph_projections' else 1) for t, n in BASE_COUNTS.items()}
                require(after['counts'] == expected and len(after['files']) == 1530, 'unexpected counts')
                for name, digest in before['files'].items():
                    require(after['files'].get(name) == digest, f'old blob changed: {name}')
                require(set(after['files']) - set(before['files']) == {target.relative_to(root).as_posix()}, 'unexpected new files')
                for table, rows in before['rows'].items():
                    new_rows = list(after['rows'][table])
                    for row in rows:
                        require(row in new_rows, f'old row changed: {table}')
                        new_rows.remove(row)
                    require(len(new_rows) == (1 if table in ('assets', 'revisions', 'generations', 'edges') else 0), f'unexpected rows: {table}')
            verify(repo.connection)
        report.update(status='created', asset_id=AID, revision=1, after=after, database_after=sha(path))
        save(backup / 'after.json', report)
        return report
    except BaseException as exc:
        # These exact output paths were proven absent before this single-asset transaction.
        files = [str(p) for p in (target, temporary) if p.exists()]
        with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)) as db:
            committed = db.execute('SELECT 1 FROM revisions WHERE asset_id=?', (AID,)).fetchone()
        if not committed:
            for p in (target, temporary):
                if p.exists():
                    p.unlink()
        save(backup / 'failure.json', dict(error=str(exc), uncommitted_files=files, rollback_cleanup=not bool(committed)))
        raise


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--apply', action='store_true')
    mode.add_argument('--dry-run', action='store_true')
    parser.add_argument('--registry', type=Path, default=DATA / 'registry.sqlite3')
    parser.add_argument('--assets', type=Path, default=DATA / 'assets')
    parser.add_argument('--backup-dir', type=Path)
    args = parser.parse_args()
    report = generate(args.registry, args.assets, apply=args.apply, backup=args.backup_dir)
    print(json.dumps({k: v for k, v in report.items() if k not in ('before', 'after')}, ensure_ascii=False, indent=2))
    if 'before' in report:
        print(json.dumps(dict(before=report['before']['counts'], files=len(report['before']['files'])), ensure_ascii=False))
