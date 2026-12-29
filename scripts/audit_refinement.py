"""Read-only full asset audit. Never opens a repository that can migrate the source DB."""
import argparse
import base64
from collections import Counter, defaultdict
import csv
import hashlib
import json
from pathlib import Path
import sqlite3


def audit(root, output):
    output.mkdir(parents=True, exist_ok=True)
    project = Path(__file__).resolve().parents[1]
    catalog = set(json.loads((project / 'cook-code-v2/config/scope_53.json').read_text('utf-8')))
    db_path = root / 'registry.sqlite3'
    before = hashlib.sha256(db_path.read_bytes()).hexdigest()
    db = sqlite3.connect(db_path.resolve().as_uri() + '?mode=ro', uri=True)
    db.row_factory = sqlite3.Row
    assets, by_recipe, all_versions = [], defaultdict(list), defaultdict(list)
    for row in db.execute('SELECT a.*,r.* FROM assets a JOIN revisions r USING(asset_id) ORDER BY a.asset_id,r.revision'):
        item = dict(row)
        item['keys'] = json.loads(row['natural_keys'])
        item['provenance'] = json.loads(row['provenance'])
        try:
            item['payload'] = json.loads((root / 'assets' / row['blob_path']).read_text('utf-8'))
        except (OSError, ValueError):
            item['payload'] = {}
            item['read_error'] = True
        all_versions[row['asset_id']].append(item)
    for versions in all_versions.values():
        item = versions[-1]
        assets.append(item)
        by_recipe[item['keys'].get('recipe_id', '')].append(item)
    snapshot_rows = [dict(r) for r in db.execute('SELECT * FROM refined_recipes')]
    registered_files = {r['blob_path'].replace('\\', '/') for rows in all_versions.values() for r in rows}
    registered_files.update(r[0].replace('\\', '/') for r in db.execute('SELECT blob_path FROM graph_projections'))
    loose_files = []
    for file in (root / 'assets').rglob('*.json'):
        relative = file.relative_to(root / 'assets').as_posix()
        if relative in registered_files:
            continue
        try:
            value = json.loads(file.read_text('utf-8'))
            loose_files.append({'path': relative, 'recipe_id': value.get('dish_id') or value.get('recipe_id'),
                                'refined_shape': isinstance(value.get('steps'), list) and isinstance(value.get('ingredients'), list)})
        except (OSError, ValueError, AttributeError):
            loose_files.append({'path': relative, 'invalid_or_unrecognized': True})
    (output / 'unregistered-json.json').write_text(json.dumps(loose_files, ensure_ascii=False, indent=2), 'utf-8')
    classification, recipe_rows, candidates, decode_counts = [], [], [], Counter()
    device_counts, device_recipes = Counter(), set()
    for item in assets:
        keys, payload = item['keys'], item['payload']
        rid = keys.get('recipe_id', '')
        group = '核心候选' if rid in catalog else '历史遗留'
        if keys.get('source_variant'):
            group = '重复/来源归档'
        elif rid not in catalog and ('测试' in rid or '验收' in rid or '联调' in rid):
            group = '测试候选'
        elif item['asset_kind'] == 'recipe' and rid not in catalog and not rid.isdigit():
            group = '待确认'
        classification.append({'asset_id': item['asset_id'], 'asset_kind': item['asset_kind'], 'recipe_id': rid, 'revision': item['revision'],
                               'classification': group, 'source_variant': keys.get('source_variant', ''), 'source': json.dumps(payload.get('source') or item['provenance'].get('metadata', {}), ensure_ascii=False),
                               'version_count': len(all_versions[item['asset_id']])})
        if payload.get('original_file_base64'):
            try:
                value = json.loads(base64.b64decode(payload['original_file_base64']).decode('utf-8-sig'))
                decode_counts[payload.get('category', '')] += 1
                item['archived_document'] = value
            except (ValueError, UnicodeError):
                pass
        if item['asset_kind'] == 'artifact' and keys.get('device_id') and keys['device_id'] != 'structured_graph':
            device_counts[keys['device_id']] += 1
            if not keys.get('source_variant'):
                device_recipes.add(rid)
    for rid in sorted(by_recipe):
        if not rid:
            continue
        members = by_recipe[rid]
        recipes = [a for a in members if a['asset_kind'] == 'recipe' and not a['keys'].get('source_variant')]
        if not recipes:
            continue
        source = recipes[0]
        raw = source['payload'].get('raw')
        refined = source['payload'].get('refined')
        snapshots = [r for r in snapshot_rows if r['recipe_id'] == rid]
        archived_refined = [a for a in members if a['payload'].get('category') == 'refined' and 'archived_document' in a]
        process = [a for a in members if a['asset_kind'] == 'process' and not a['keys'].get('source_variant')]
        devices = [a for a in members if a['asset_kind'] == 'artifact' and a['keys'].get('device_id') and a['keys']['device_id'] != 'structured_graph' and not a['keys'].get('source_variant')]
        graphs = [a for a in members if a['asset_kind'] == 'artifact' and a['keys'].get('category') == 'structured_graph' and not a['keys'].get('source_variant')]
        reasons = []
        if raw is None:
            reasons.append('主资产缺少原始层；禁止从工艺反造原文')
        if refined and not refined.get('_source_provenance'):
            reasons.append('内嵌精细化无当前原始内容哈希关联')
        if snapshots:
            reasons.append('存在独立快照；旧列表未按来源哈希统一登记')
        if archived_refined:
            reasons.append(f'另有{len(archived_refined)}份精细化来源文件')
        if rid not in catalog:
            reasons.append('不在专家53ID清单；需确认归属')
        group = next(r['classification'] for r in classification if r['asset_id'] == source['asset_id'])
        row = {'序号': len(recipe_rows) + 1, '菜谱名称': source['payload'].get('name', rid), '原始菜谱ID': source['asset_id'], '菜谱ID': rid,
               '原始菜谱版本': source['revision'], '原始内容存在': raw is not None,
               '精细化菜谱ID': source['asset_id'] + '#refined' if refined else ('refined_recipes:' + rid if snapshots else ''),
               '精细化菜谱版本': max((r['revision'] for r in snapshots), default=source['revision'] if refined else 0),
               '是否存在精细化菜谱': bool(refined or snapshots), '标准工艺ID': ';'.join(a['asset_id'] for a in process),
               '是否存在标准工艺': bool(process), '设备工艺数量': len(devices),
               '是否存在BTBU工艺': any(a['keys']['device_id'] == 'btbu_robot' for a in devices),
               '是否存在Midea工艺': any(a['keys']['device_id'] == 'midea_steam_roast' for a in devices),
               '是否存在OpenFire工艺': any(a['keys']['device_id'] == 'openfire_household' for a in devices),
               '是否存在知识图谱': bool(graphs), '数据来源': source['provenance']['generator_id'], '数据归属': group,
               '精细化状态': '来源待核验' if refined or snapshots else '缺失', '异常说明': '；'.join(reasons),
               '关联资产ID': ';'.join(a['asset_id'] for a in members), '原始历史版本数': len(all_versions[source['asset_id']])}
        recipe_rows.append(row)
        if rid not in catalog and not rid.isdigit():
            candidates.append(row)
    def csv_write(name, rows):
        if rows:
            with (output / name).open('w', encoding='utf-8-sig', newline='') as stream:
                writer = csv.DictWriter(stream, fieldnames=rows[0].keys())
                writer.writeheader(); writer.writerows(rows)
    csv_write('all-assets.csv', classification)
    csv_write('all-recipes.csv', recipe_rows)
    csv_write('core-53-candidates.csv', [r for r in recipe_rows if r['菜谱ID'] in catalog])
    csv_write('additional-candidates.csv', candidates)
    # Preserve the full ID and revision relationship map for review and restoration.
    (output / 'relationships.json').write_text(json.dumps({'edges': [dict(r) for r in db.execute('SELECT * FROM edges')],
        'projections': [dict(r) for r in db.execute('SELECT * FROM graph_projections')], 'manual_events': [dict(r) for r in db.execute('SELECT * FROM kb_events')],
        'versions': {aid: [{k: v for k, v in r.items() if k not in ('payload', 'archived_document')} for r in versions] for aid, versions in all_versions.items()}}, ensure_ascii=False, indent=2), 'utf-8')
    summary = {'data_root': str(root.resolve()), 'source_sha256_before': before,
               'asset_counts': dict(Counter(a['asset_kind'] for a in assets)), 'total_revisions': sum(map(len, all_versions.values())),
               'primary_recipe_count': len(recipe_rows), 'primary_with_raw': sum(r['原始内容存在'] for r in recipe_rows),
               'primary_embedded_refined': sum(bool(a['payload'].get('refined')) for a in assets if a['asset_kind'] == 'recipe' and not a['keys'].get('source_variant')),
               'snapshot_rows': len(snapshot_rows), 'snapshot_recipe_ids': len({r['recipe_id'] for r in snapshot_rows}),
               'unregistered_json_files': len(loose_files),
               'catalog_id_count': len(catalog), 'catalog_with_raw': sum(r['原始内容存在'] for r in recipe_rows if r['菜谱ID'] in catalog),
               'device_counts_all': dict(device_counts), 'device_distinct_primary_recipes': len(device_recipes),
               'classification_counts': dict(Counter(r['classification'] for r in classification)), 'archived_json_categories': dict(decode_counts),
               'unconfirmed_candidates': [r['菜谱ID'] for r in candidates]}
    deleted_ids = {r[0] for r in db.execute('SELECT recipe_id FROM recipe_metadata WHERE deleted_at IS NOT NULL')}
    summary['old_current_raw_count'] = sum(r['原始内容存在'] and r['菜谱ID'] not in deleted_ids for r in recipe_rows)
    summary['old_current_embedded_refined_count'] = sum(bool(a['payload'].get('refined')) for a in assets if a['asset_kind'] == 'recipe' and not a['keys'].get('source_variant') and a['keys'].get('recipe_id') not in deleted_ids)
    db.close()
    summary['source_sha256_after'] = hashlib.sha256(db_path.read_bytes()).hexdigest()
    if summary['source_sha256_after'] != before:
        raise RuntimeError('Source DB changed during read-only audit; review concurrent writes')
    (output / 'audit-summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2), 'utf-8')
    print(json.dumps(summary, ensure_ascii=True, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--data-root', type=Path, required=True)
    parser.add_argument('--output', type=Path, default=Path('docs/refinement'))
    args = parser.parse_args()
    audit(args.data_root, args.output)
