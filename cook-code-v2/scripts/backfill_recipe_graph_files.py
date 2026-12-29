"""Backfill independent graph files for the approved scope; default is read-only."""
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

from cooking.graph.store import ensure_graph_file, export_graph, valid_graph_file, GraphFileError, compatibility
from cooking.graph.legacy_source import recipe_graph_json
from cooking.graph.layered_svg import render_layered_svg
from cooking.infra.asset_store import AssetStore
from cooking.infra.registry import SQLiteAssetRepository

DATA = ROOT / 'var/graph-demo'
BASE = dict(assets=1452, revisions=1482, generations=1273, edges=100, graph_projections=49)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True).encode('utf8')).hexdigest()


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + '\n', encoding='utf8')


def verify(db):
    require(db.execute('PRAGMA integrity_check').fetchone()[0] == 'ok', 'integrity_check failed')
    require(not db.execute('PRAGMA foreign_key_check').fetchall(), 'foreign_key_check failed')


def baseline_evidence(repo):
    rid = 'dish_清炒山药'
    env = repo.get('artifact', f'artifact:{rid}:openfire_household', 1)
    require(env.revision.status == 'valid' and env.provenance.generator_id == 'device-adapter:openfire'
            and env.provenance.generator_version == '1.0', 'confirmed OpenFire artifact differs')
    require(any(s.asset_id == f'process:{rid}' and s.revision == 1 for s in env.provenance.inputs), 'OpenFire lineage differs')
    db = repo.connection
    task_id = 'bb26dc487aa246e78feecc15d7250547'
    task = db.execute('SELECT recipe_id,device_id,status FROM execution_tasks WHERE task_id=?', (task_id,)).fetchone()
    events = db.execute('SELECT count(*) FROM execution_task_events WHERE task_id=?', (task_id,)).fetchone()[0]
    require(task and tuple(task[:2]) == (rid, 'openfire_household') and events == 4, 'confirmed task history differs')
    devices = dict(db.execute("""SELECT json_extract(natural_keys,'$.device_id'),count(*)
        FROM assets JOIN revisions USING(asset_id) WHERE asset_kind='artifact' AND status='valid'
        AND json_extract(natural_keys,'$.device_id') IS NOT NULL GROUP BY json_extract(natural_keys,'$.device_id')"""))
    require(devices == dict(btbu_robot=29, midea_steam_roast=20, openfire_household=2), 'execution inventory differs')
    return dict(artifact_id=env.asset_id, revision=1, content_hash=env.revision.content_hash,
                task_id=task_id, task_status=task[2], task_events=events, execution_files=devices)


def snapshot(repo):
    db = repo.connection
    tables = [r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]
    rows = {t: sorted(digest(list(r)) for r in db.execute(f'SELECT * FROM "{t}"')) for t in tables}
    files = {p.relative_to(repo.blob_root).as_posix(): sha(p) for p in repo.blob_root.rglob('*') if p.is_file()}
    statuses = dict(db.execute('SELECT status,count(*) FROM revisions GROUP BY status').fetchall())
    return dict(counts={t: len(rows[t]) for t in BASE}, rows=rows, files=files, statuses=statuses)


def graph_summaries(repo, ids):
    store = AssetStore(repo)
    result = {}
    for rid in ids:
        doc = recipe_graph_json(store, rid)['document']
        result[rid] = dict(document_sha256=digest(doc),
                          svg_sha256=hashlib.sha256(render_layered_svg(doc, historical=True).encode('utf8')).hexdigest())
    return result


def inspect(repo, ids):
    plan = []
    for rid in ids:
        recipe = repo.latest_for_recipe(rid)['recipe']
        require(recipe is not None, f'missing recipe: {rid}')
        action = 'legacy' if recipe.revision.status == 'legacy' else 'existing' if valid_graph_file(repo, rid) else 'create'
        require(recipe.revision.status in ('valid', 'legacy'), f'unsupported recipe status: {rid}')
        if action == 'create':
            try:
                export_graph(recipe, historical=True)
            except GraphFileError as exc:
                plan.append(dict(recipe_id=rid, recipe_revision=recipe.revision.revision, action='blocked', errors=exc.errors))
                continue
            require(not repo.revisions('artifact', f'artifact:{rid}:structured_graph'), f'unexpected graph history: {rid}')
        plan.append(dict(recipe_id=rid, recipe_revision=recipe.revision.revision, action=action))
    require(len(plan) == 53 and sum(p['action'] == 'legacy' for p in plan) == 6, 'scope inventory differs')
    return plan


def backfill(path, root, *, apply=False, backup=None):
    path, root = path.resolve(strict=True), root.resolve(strict=True)
    ids = json.loads((ROOT / 'config/scope_53.json').read_text(encoding='utf8'))
    with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)) as db:
        db.row_factory = sqlite3.Row
        db.execute('BEGIN')
        verify(db)
        repo = SQLiteAssetRepository.__new__(SQLiteAssetRepository)
        repo.connection, repo.database, repo.blob_root, repo._atomic_depth = db, path, root, 0
        before = snapshot(repo)
        evidence = baseline_evidence(repo)
        plan = inspect(repo, ids)
        graphs = graph_summaries(repo, ids)
        todo = [p for p in plan if p['action'] == 'create']
        blocked = [p for p in plan if p['action'] == 'blocked']
        compatible = {p['recipe_id']: compatibility(export_graph(repo.latest_for_recipe(p['recipe_id'])['recipe'], historical=True))
                      for p in plan if p['action'] in ('create', 'existing')}
        report = dict(status='dry_run', before=before, plan=plan, graphs_before=graphs, pending=len(todo),
                      skipped=len(plan)-len(todo)-len(blocked), blocked=blocked, compatibility=compatible,
                      baseline_evidence=evidence, created=0)
        if blocked:
            report['status'] = 'blocked'
            if apply:
                raise GraphFileError([f'{p["recipe_id"]}: {"; ".join(p["errors"])}' for p in blocked])
            return report
        if not apply or not todo:
            return report
        require(len(todo) == 47 and before['counts'] == BASE and len(before['files']) == 1531
                and before['statuses'] == dict(valid=147, legacy=1335), 'production baseline differs; refusing write')
        stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
        backup = (backup or path.parent / 'backups' / ('graph-files-backfill-' + stamp)).resolve()
        require(not backup.is_relative_to(root), 'backup inside assets is forbidden')
        backup.mkdir(parents=True, exist_ok=False)
        saved = backup / 'registry.sqlite3'
        with closing(sqlite3.connect(saved)) as dest:
            db.backup(dest)
            verify(dest)
        require(sha(saved), 'empty backup hash')
        report.update(backup=str(backup), backup_sha256=sha(saved), database_before=sha(path))
        save(backup / 'manifest.json', report)
    targets = [root / 'artifact' / f'artifact:{p["recipe_id"]}:structured_graph'.replace(':', '_') / 'r1.json' for p in todo]
    require(all(not p.exists() and not p.with_suffix('.tmp').exists() for p in targets), 'output file exists')
    try:
        with SQLiteAssetRepository(path, root) as repo:
            with repo.atomic():
                require(snapshot(repo) == before and inspect(repo, ids) == plan, 'store changed after backup')
                created = []
                for item in todo:
                    rid = item['recipe_id']
                    ref, new = ensure_graph_file(repo, repo.latest_for_recipe(rid)['recipe'])
                    require(new and ref.asset_id == f'artifact:{rid}:structured_graph' and ref.revision == 1, f'unexpected graph: {rid}')
                    created.append(dict(recipe_id=rid, asset_id=ref.asset_id, revision=ref.revision, content_hash=ref.content_hash))
                after = snapshot(repo)
                require(after['counts'] == {t: n + (0 if t == 'graph_projections' else 47) for t, n in BASE.items()}, 'unexpected counts')
                require(after['statuses'] == dict(valid=194, legacy=1335), 'unexpected revision statuses')
                for table, rows in before['rows'].items():
                    new_rows = list(after['rows'][table])
                    for row in rows:
                        require(row in new_rows, f'old row changed: {table}')
                        new_rows.remove(row)
                    require(len(new_rows) == (47 if table in ('assets', 'revisions', 'generations', 'edges') else 0), f'extra changes: {table}')
                require(all(after['files'].get(p) == h for p, h in before['files'].items()), 'old blob changed')
                require(set(after['files']) - set(before['files']) == {p.relative_to(root).as_posix() for p in targets}, 'unexpected new files')
                after_graphs = graph_summaries(repo, ids)
                require(graphs == after_graphs, 'graph document/SVG changed')
                require(sum(p['action'] == 'existing' for p in inspect(repo, ids)) == 47, 'incomplete backfill')
                verify(repo.connection)
            verify(repo.connection)
        report.update(status='created', after=after, graphs_after=after_graphs, created=len(created), assets=created,
                      database_after=sha(path), graph_documents_equal=53, graph_svgs_equal=53)
        save(backup / 'after.json', report)
        return report
    except BaseException as exc:
        files = [str(p) for target in targets for p in (target, target.with_suffix('.tmp')) if p.exists()]
        with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)) as db:
            committed = any(db.execute('SELECT 1 FROM revisions WHERE asset_id=?', (f'artifact:{p["recipe_id"]}:structured_graph',)).fetchone() for p in todo)
        if not committed:
            for target in targets:
                for p in (target, target.with_suffix('.tmp')):
                    if p.exists():
                        p.unlink()
        save(backup / 'failure.json', dict(error=str(exc), uncommitted_files=files, rollback_cleanup=not committed))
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
    result = backfill(args.registry, args.assets, apply=args.apply, backup=args.backup_dir)
    print(json.dumps({k: result[k] for k in ('status', 'pending', 'skipped', 'blocked', 'created', 'backup', 'backup_sha256', 'graph_documents_equal', 'graph_svgs_equal') if k in result}, ensure_ascii=False, indent=2))
    totals = {}
    for item in result['compatibility'].values():
        for tolerance in item['tolerances']:
            totals[tolerance['code']] = totals.get(tolerance['code'], 0) + tolerance['count']
    print('compatibility', json.dumps(dict(recipes=len(result['compatibility']),
          strict_passed=sum(not c['strict_errors'] for c in result['compatibility'].values()), tolerances=totals)))
    for key in ('before', 'after'):
        if key in result:
            print(key, json.dumps(dict(counts=result[key]['counts'], statuses=result[key]['statuses'], files=len(result[key]['files']))))
