"""Normalize storage paths on a deployment snapshot only; never use on a live store."""
import argparse
import json
from pathlib import Path, PurePosixPath
import sqlite3

from snapshot import sha


def normalize(snapshot):
    snapshot = snapshot.resolve(strict=True)
    manifest_path = snapshot / 'manifest.json'
    manifest = json.loads(manifest_path.read_text(encoding='utf8'))
    database = snapshot / 'registry.sqlite3'
    if manifest.get('linux_seed'):
        if sha(database) != manifest['database_sha256']:
            raise ValueError('Normalized seed changed after preparation')
        return manifest
    if sha(database) != manifest['database_sha256']:
        raise ValueError('Snapshot database differs from manifest')
    original_hash = sha(database)
    counts = {}
    with sqlite3.connect(database) as db:
        try:
            db.execute('BEGIN IMMEDIATE')
            for table in ('revisions', 'graph_projections'):
                rows = db.execute(f'SELECT rowid,blob_path FROM {table}').fetchall()
                changed = 0
                for rowid, path in rows:
                    portable = path.replace('\\', '/')
                    parts = PurePosixPath(portable)
                    if parts.is_absolute() or '..' in parts.parts or ':' in portable:
                        raise ValueError('Blob path is not a safe relative path')
                    target = snapshot / 'assets' / portable
                    if not target.is_file():
                        raise ValueError('Seed blob does not exist')
                    expected = manifest['blob_sha256'][portable]
                    if sha(target) != expected:
                        raise ValueError('Seed blob hash mismatch')
                    if portable != path:
                        db.execute(f'UPDATE {table} SET blob_path=? WHERE rowid=?', (portable, rowid))
                        changed += 1
                counts[table] = changed
            if db.execute('PRAGMA integrity_check').fetchone()[0] != 'ok' or db.execute('PRAGMA foreign_key_check').fetchall():
                raise ValueError('Normalized seed failed integrity checks')
            db.commit()
        except BaseException:
            db.rollback()
            raise
    manifest.update(linux_seed=True, original_database_sha256=original_hash,
                    database_sha256=sha(database), normalized_blob_paths=counts)
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    return manifest


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('snapshot', type=Path)
    args = parser.parse_args()
    report = normalize(args.snapshot)
    print(json.dumps({k: report[k] for k in ('linux_seed', 'original_database_sha256', 'database_sha256', 'normalized_blob_paths')}, indent=2))
