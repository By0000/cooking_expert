"""Preserve the second runtime dataset and copy missing assets ONLY into isolated acceptance."""
import json
from pathlib import Path
import shutil
import sqlite3


root = Path(__file__).resolve().parents[1]
source = root / 'cook-code-v2/.tmp/device-naming'
target = root / 'var/refinement-acceptance'
backup = root / 'var/refinement-expert-evidence'
assert target.resolve() != (root / 'cook-code-v2/var/graph-demo').resolve()
backup.mkdir(parents=True, exist_ok=True)
original = sqlite3.connect(source.resolve().as_uri() + '/registry.sqlite3?mode=ro', uri=True)
original.row_factory = sqlite3.Row
if not (backup / 'registry.sqlite3').exists():
    with sqlite3.connect(backup / 'registry.sqlite3') as evidence:
        original.backup(evidence)
if not (backup / 'assets').exists():
    shutil.copytree(source / 'assets', backup / 'assets')
with sqlite3.connect(target / 'registry.sqlite3') as destination:
    destination.row_factory = sqlite3.Row
    known = {row[0] for row in destination.execute('SELECT asset_id FROM assets')}
    missing = [row for row in original.execute('SELECT * FROM assets') if row['asset_id'] not in known]
    added = []
    for asset in missing:
        destination.execute('INSERT INTO assets VALUES(?,?,?,?)', tuple(asset))
        for version in original.execute('SELECT * FROM revisions WHERE asset_id=?', (asset['asset_id'],)):
            file = target / 'assets' / version['blob_path']
            file.parent.mkdir(parents=True, exist_ok=True)
            if file.exists() and file.read_bytes() != (source / 'assets' / version['blob_path']).read_bytes():
                raise RuntimeError('Immutable blob collision')
            if not file.exists():
                shutil.copy2(source / 'assets' / version['blob_path'], file)
            destination.execute('INSERT INTO revisions VALUES(' + ','.join('?' for _ in version) + ')', tuple(version))
            generation = original.execute('SELECT * FROM generations WHERE gen_key=?', (version['gen_key'],)).fetchone()
            if generation:
                destination.execute('INSERT OR IGNORE INTO generations VALUES(?,?,?)', tuple(generation))
        for edge in original.execute('SELECT * FROM edges WHERE dst_asset_id=? OR src_asset_id=?', (asset['asset_id'], asset['asset_id'])):
            destination.execute('INSERT OR IGNORE INTO edges VALUES(?,?,?,?,?,?)', tuple(edge))
        added.append({'asset_id': asset['asset_id'], 'natural_keys': json.loads(asset['natural_keys'])})
original.close()
(root / 'docs/refinement/runtime-data-difference.json').write_text(json.dumps({'expert_runtime': str(source), 'management_runtime': str(root / 'cook-code-v2/var/graph-demo'), 'evidence_backup': str(backup), 'isolated_target': str(target), 'assets_preserved_in_isolation': added}, ensure_ascii=False, indent=2), 'utf-8')
print('Additional runtime assets preserved in isolation:', len(added))
