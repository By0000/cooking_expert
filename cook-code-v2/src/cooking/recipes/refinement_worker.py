"""Independent durable worker. Reuses the original adapt/standardize/refine pipeline."""
from __future__ import annotations

import argparse
import os
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from cook_data_core.registry import SQLiteAssetRepository
from cook_data_core import refinement as queue
from cooking.compiler.pipeline import prepare_refined_recipe
from cooking.cdm.lifecycle import as_refined
from cooking.core.config import load_toml
from cooking.llm.gateway import observe_calls


def execute(database, blobs, *, processor=None):
    owner = uuid.uuid4().hex
    with SQLiteAssetRepository(database, blobs) as repo:
        task = queue.claim(repo, owner)
    if not task:
        return False
    stop = threading.Event()
    def renew():
        while not stop.wait(10):
            with SQLiteAssetRepository(database, blobs) as repo:
                if not queue.heartbeat(repo, task['job_id'], owner):
                    return
    thread = threading.Thread(target=renew, daemon=True)
    thread.start()
    try:
        with SQLiteAssetRepository(database, blobs) as repo:
            source = repo.get('recipe', task['source_asset_id'], task['source_revision'])
        records = []
        with observe_calls(records):
            prepared = (processor or prepare_refined_recipe)(raw_content=source.payload['raw'], input_type=task['input_type'], recipe_id=task['recipe_id'])
        if any(r.get('failed') for r in records):
            raise RuntimeError('A refinement stage failed; fallback result is not publishable')
        value = prepared['recipe']
        as_refined(value)
        queue.validate_refined(value, task['recipe_id'])
        if processor is None and not records:
            raise RuntimeError('No model execution was recorded')
        with SQLiteAssetRepository(database, blobs) as repo:
            queue.finish(repo, task['job_id'], owner, value, model={'calls': records})
    except Exception as exc:
        with SQLiteAssetRepository(database, blobs) as repo:
            queue.finish(repo, task['job_id'], owner, error=exc, model={'calls': records} if 'records' in locals() else {})
    finally:
        stop.set()
        thread.join(timeout=2)
    return True


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--data-root', type=Path, required=True)
    parser.add_argument('--concurrency', type=int, default=None)
    parser.add_argument('--once', action='store_true')
    parser.add_argument('--scan', action='store_true')
    parser.add_argument('--apply', action='store_true', help='enqueue previewed core IDs; may cause model calls when worker runs')
    parser.add_argument('--allow-model-calls', action='store_true')
    parser.add_argument('--watch-only', action='store_true', help='keep worker online without consuming paid tasks')
    parser.add_argument('--restore-candidates', action='store_true', help='restore historical results as unverified candidates only')
    args = parser.parse_args()
    database, blobs = args.data_root / 'registry.sqlite3', args.data_root / 'assets'
    if not database.exists():
        parser.error('registry.sqlite3 does not exist')
    if args.scan:
        import json
        with SQLiteAssetRepository(database, blobs) as repo:
            print(json.dumps(queue.scan(repo, apply=args.apply), ensure_ascii=False, indent=2))
        return
    if args.restore_candidates:
        import json
        with SQLiteAssetRepository(database, blobs) as repo:
            print(json.dumps(queue.restore_candidates(repo), ensure_ascii=False, indent=2))
        return
    if args.watch_only:
        print('Worker online in watch-only mode; model execution disabled', flush=True)
        while True:
            time.sleep(10)
    if not args.allow_model_calls:
        parser.error('Worker requires --allow-model-calls; scan is dry-run by default')
    concurrency = args.concurrency or int(load_toml('app.toml')['limits'].get('max_concurrency', 2))
    if not 1 <= concurrency <= 16:
        parser.error('concurrency must be between 1 and 16')
    os.environ['COOKING_REFINEMENT_CONCURRENCY'] = str(concurrency)
    def run():
        while True:
            consumed = execute(database, blobs)
            if args.once:
                return
            if not consumed:
                time.sleep(2)
    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        futures = [pool.submit(run) for _ in range(concurrency)]
        for future in futures:
            future.result()


if __name__ == '__main__':
    main()
