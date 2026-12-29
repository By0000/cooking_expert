"""Preflight all six on an isolated copy, then append validated results atomically."""
from __future__ import annotations

import argparse
from contextlib import closing
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import uuid

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from cooking.cdm.canonical import canonical_from_dict
from cooking.compiler.pipeline import CompileResult
from cooking.graph.legacy_json import validate_legacy_graph_json
from cooking.graph.layered_svg import render_layered_svg
from cooking.infra.asset_store import AssetStore
from cooking.infra.registry import SQLiteAssetRepository
from cooking.recipes.service import RecipeService
from cooking.recipes.refined_store import latest_refined, save_refined_snapshot

DEFAULT_DISHES = ['dish_宫保鸡丁', 'dish_番茄炒鸡蛋', 'dish_联调验证鸡肉土豆炖菜20261028B', 'dish_西红柿炒鸡蛋', 'dish_酸辣土豆丝', 'dish_青椒炒肉丝']


def copy_store(database, assets, destination):
    destination.mkdir(parents=True, exist_ok=False)
    with closing(sqlite3.connect(database.resolve().as_uri() + '?mode=ro', uri=True)) as source:
        with closing(sqlite3.connect(destination / 'registry.sqlite3')) as target:
            source.backup(target)
            if target.execute('PRAGMA integrity_check').fetchone() != ('ok',):
                raise RuntimeError('SQLite backup integrity check failed')
    shutil.copytree(assets, destination / 'assets')


def hashes(assets):
    return {str(path.relative_to(assets)): {'sha256': hashlib.sha256(path.read_bytes()).hexdigest(), 'mtime_ns': path.stat().st_mtime_ns}
            for path in assets.rglob('*') if path.is_file()}


def database_hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def require_port_stopped():
    result = subprocess.run(['netstat', '-ano', '-p', 'TCP'], capture_output=True, text=True)
    if result.returncode or not result.stdout.strip():
        raise RuntimeError('无法核实 8003 监听状态，禁止生产写入')
    for line in result.stdout.splitlines():
        fields = line.split()
        if len(fields) >= 4 and fields[0] == 'TCP' and fields[1].rsplit(':', 1)[-1] == '8003' and fields[3] == 'LISTENING':
            raise RuntimeError('待负责人关闭 8003 后执行 --apply')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--registry', type=Path, default=ROOT / 'var/graph-demo/registry.sqlite3')
    parser.add_argument('--assets', type=Path, default=ROOT / 'var/graph-demo/assets')
    parser.add_argument('--dishes', nargs='+', default=DEFAULT_DISHES)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument('--dry-run', action='store_true')
    modes.add_argument('--preflight', action='store_true', help='Compile with real configured models on an isolated copy only')
    modes.add_argument('--apply', action='store_true')
    parser.add_argument('--backup-dir', type=Path)
    args = parser.parse_args()
    if not set(args.dishes) <= set(DEFAULT_DISHES):
        parser.error('只允许重编译已授权的六道菜谱')
    if args.apply and sorted(args.dishes) != sorted(DEFAULT_DISHES):
        parser.error('apply requires the complete six-dish batch')
    stamp = datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S') + '-' + uuid.uuid4().hex[:8]
    work = ROOT / '.tmp/v2-14' / stamp
    copy_store(args.registry, args.assets, work)
    report = {'mode': 'apply' if args.apply else 'preflight' if args.preflight else 'dry-run', 'registry': str(args.registry), 'isolated': str(work), 'dishes': [], 'production_written': False}
    def record():
        (work / 'execution.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    before_files = hashes(args.assets)
    before_database = database_hash(args.registry)
    report['before_database_sha256'] = before_database
    (work/'before-assets.json').write_text(json.dumps(before_files, ensure_ascii=False, indent=2), encoding='utf-8')
    try:
        with SQLiteAssetRepository(work / 'registry.sqlite3', work / 'assets') as repo:
            service = RecipeService(AssetStore(repo))
            staged = []
            for rid in args.dishes:
                detail = service.detail(rid)
                report['dishes'].append({'recipe_id': rid, 'before_revision': detail['latest_revision'], 'before_state': detail['asset_state'],
                                         'raw_present': bool(detail['layers']['raw']), 'status': 'not_attempted'})
            record()
            for rid in args.dishes:
                detail = service.detail(rid)
                row = next(item for item in report['dishes'] if item['recipe_id'] == rid)
                record()
                if not (args.apply or args.preflight):
                    continue
                row['status'] = 'attempting'
                record()
                raw = detail['layers']['raw']
                if not isinstance(raw, str) or not raw.strip(): raise ValueError('目标菜谱缺少可用原始文本')
                def progress(stage, value):
                    row['stage'] = stage; record()
                    print(json.dumps({'recipe_id': rid, 'stage': stage}, ensure_ascii=False), flush=True)
                output = service.refine_and_compile(raw_content=raw, input_type='markdown' if raw.lstrip().startswith('#') else 'text', target_recipe_id=rid, progress=progress)
                row['result'], row['status'] = output, output['status']; record()
                if output['status'] != 'MISS' or output['revision'] <= row['before_revision'] or not output.get('refined_revision'):
                    raise RuntimeError('隔离重编译未成功，已停止，生产库未写入')
                current = repo.latest_for_recipe(rid)
                payload = current['recipe'].payload
                errors = validate_legacy_graph_json(payload['graph_json'])
                if errors: raise ValueError('隔离图谱未通过严格校验')
                graph = repo.get('artifact', f'artifact:{rid}:structured_graph')
                if graph.revision.status != 'valid' or graph.revision.revision != 1 or graph.payload != payload['graph_json']:
                    raise RuntimeError('隔离独立图谱文件缺失或版本不正确')
                row['graph_asset'] = {'asset_id': graph.asset_id, 'revision': graph.revision.revision}
                render_layered_svg(payload['graph_json'], historical=False)
                row['generation_mode'] = current['process'].provenance.metadata['generation_mode']
                row['llm'] = current['process'].provenance.metadata['llm']
                record()
                if row['generation_mode'] != 'llm' or not all((row['llm'] or {}).get(k) for k in ('provider','model')):
                    raise RuntimeError('Real process fill required')
                if not all(payload.get(k) for k in ('raw','refined','canonical','graph_json')) or service.detail(rid)['freshness'] != 'current':
                    raise RuntimeError('Invalid staged layers')
                row['recipe_hash'] = current['recipe'].revision.content_hash
                row['process_hash'] = current['process'].revision.content_hash
                staged.append((rid, payload, current['process'].payload, current['process'].provenance.metadata, latest_refined(repo, rid)))
            if args.apply:
                # Do not call any model during promotion. Nothing is promoted unless all six preflight results passed.
                require_port_stopped()
                backup = args.backup_dir or args.registry.parent / 'backups' / ('recompile-' + stamp)
                copy_store(args.registry, args.assets, backup)
                if hashes(backup / 'assets') != before_files:
                    raise RuntimeError('资产备份校验失败')
                report['backup'] = str(backup)
                if hashes(args.assets) != before_files or database_hash(args.registry) != before_database:
                    raise RuntimeError('生产数据在预检期间发生变化，停止写入')
                with SQLiteAssetRepository(args.registry, args.assets) as production:
                    store = AssetStore(production)
                    with production.atomic():
                        for rid, payload, process, metadata, snapshot in staged:
                            save_refined_snapshot(production, rid, snapshot['refined'], snapshot['provenance'], snapshot['source_hash'])
                            canonical = canonical_from_dict(payload['canonical'])
                            saved = store.save_compile_result(CompileResult('ok', 'complete', canonical=canonical, refined=payload['refined'], standard_process=process, process_metadata=metadata), raw_content=payload['raw'])
                            row = next(item for item in report['dishes'] if item['recipe_id'] == rid)
                            if saved.status != 'MISS' or saved.recipe.content_hash != row['recipe_hash'] or saved.process.content_hash != row['process_hash']:
                                raise RuntimeError('Promotion mismatch')
                            row['after_revision'] = saved.recipe.revision
                report['production_written'] = True
                after_files = hashes(args.assets)
                if any(after_files.get(path) != value for path, value in before_files.items()):
                    raise RuntimeError('发现旧资产文件变化，请根据完整备份人工核对')
                report['after_database_sha256'] = database_hash(args.registry)
                (work/'after-assets.json').write_text(json.dumps(after_files, ensure_ascii=False, indent=2), encoding='utf-8')
        report['status'] = 'complete' if args.apply else 'preflight_complete' if args.preflight else 'dry_run_complete'
    except Exception as exc:
        if 'row' in locals() and row.get('status') == 'attempting':
            row['status'] = 'failed'
        report['exception_chain'] = []
        while exc is not None:
            report['exception_chain'].append(type(exc).__name__)
            exc = exc.__cause__ or exc.__context__
        report.update(status='blocked', error_type=report["exception_chain"][0], message='重编译未通过预检；具体阶段结果保存在隔离执行记录中')
        report['production_database_unchanged'] = database_hash(args.registry) == before_database
        report['production_assets_unchanged'] = hashes(args.assets) == before_files
        record()
        print(json.dumps({'status': 'blocked', 'production_written': report['production_written'], 'evidence': str(work / 'execution.json')}, ensure_ascii=False), flush=True)
        return 1
    record()
    print(json.dumps(report, ensure_ascii=False), flush=True)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
