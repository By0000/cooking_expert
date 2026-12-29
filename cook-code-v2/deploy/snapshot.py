"""Read-only online seed backup. Run again immediately before a deployment transfer."""
import argparse
from contextlib import closing
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
import sqlite3


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def snapshot(project, output):
    project, output = project.resolve(strict=True), output.resolve()
    source = project / 'var/graph-demo'
    if output.exists() or not output.is_relative_to(project / '.tmp'):
        raise ValueError('Output must be a new directory inside project/.tmp')
    output.mkdir(parents=True)
    database = output / 'registry.sqlite3'
    with closing(sqlite3.connect((source / 'registry.sqlite3').as_uri() + '?mode=ro', uri=True)) as src:
        with closing(sqlite3.connect(database)) as dst:
            src.backup(dst)
    shutil.copytree(source / 'assets', output / 'assets')
    with closing(sqlite3.connect(database.as_uri() + '?mode=ro', uri=True)) as db:
        if db.execute('PRAGMA integrity_check').fetchone()[0] != 'ok' or db.execute('PRAGMA foreign_key_check').fetchall():
            raise ValueError('Snapshot integrity/foreign-key check failed')
        for (blob,) in db.execute('SELECT blob_path FROM revisions'):
            target = output / 'assets' / blob.replace('\\', '/')
            if not target.resolve().is_relative_to(output / 'assets') or not target.is_file():
                raise ValueError('Snapshot blob missing or outside assets')
        counts = {name: db.execute(f'SELECT count(*) FROM "{name}"').fetchone()[0] for (name,) in
                  db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name").fetchall()}
        files = {p.relative_to(output / 'assets').as_posix(): sha(p) for p in (output / 'assets').rglob('*') if p.is_file()}
        recipes = []
        for aid, keys, status, blob in db.execute('''SELECT a.asset_id,a.natural_keys,r.status,r.blob_path
            FROM assets a JOIN revisions r USING(asset_id) WHERE a.asset_kind='recipe'
            AND r.revision=(SELECT max(x.revision) FROM revisions x WHERE x.asset_id=a.asset_id) ORDER BY a.asset_id'''):
            keys = json.loads(keys)
            if keys.get('source_variant'):
                continue
            document = json.loads((output / 'assets' / blob.replace('\\', '/')).read_bytes())
            recipes.append(dict(recipe_id=keys['recipe_id'], status=status, name=document.get('name')))
    report = dict(utc=datetime.now(timezone.utc).isoformat(), counts=counts, blobs=len(files),
                  database_sha256=sha(database), total_bytes=sum(p.stat().st_size for p in output.rglob('*') if p.is_file()),
                  integrity_check='ok', foreign_key_check=[], recipe_ids=recipes, blob_sha256=files)
    (output / 'manifest.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    report = snapshot(args.project, args.output)
    print(json.dumps({k: v for k, v in report.items() if k not in ('recipe_ids', 'blob_sha256')}, ensure_ascii=False, indent=2))
