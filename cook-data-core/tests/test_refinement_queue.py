"""Isolated deterministic test doubles. No real model or device is invoked."""
import json
import os
from pathlib import Path
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

from cook_data_core.registry import SQLiteAssetRepository
from cook_data_core.models import Provenance
from cook_data_core import refinement as q


class QueueTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.db = self.root / 'registry.sqlite3'
        self.blobs = self.root / 'assets'
        self.env = patch.dict(os.environ, {'COOKING_AUTO_REFINE': '1'})
        self.env.start()
        self.repo = self.open()

    def tearDown(self):
        self.repo.close()
        self.env.stop()
        self.temp.cleanup()

    def open(self):
        return SQLiteAssetRepository(self.db, self.blobs)

    def raw(self, note='one', rid=None):
        return q.save_raw(self.repo, {'name': 'Test recipe', 'ingredients': ['potato'], 'steps': ['cook'], 'note': note}, recipe_id=rid)

    def result(self, source, note='refined'):
        return {'dish_id': source.natural_keys['recipe_id'], 'name': 'Test recipe', 'ingredients': [{'name': 'potato', 'amount': 100, 'unit': 'g'}], 'steps': [note]}

    def test_new_source_and_job_are_atomic(self):
        with self.assertRaises(RuntimeError):
            with self.repo.atomic():
                self.raw()
                raise RuntimeError('rollback')
        self.assertEqual(self.repo.connection.execute('SELECT count(*) FROM assets').fetchone()[0], 0)
        self.assertEqual(self.repo.connection.execute('SELECT count(*) FROM refinement_jobs').fetchone()[0], 0)

    def test_duplicate_content_reuses_identity_and_task(self):
        first, second = self.raw(), self.raw()
        self.assertEqual(first.asset_id, second.asset_id)
        self.assertEqual(self.repo.connection.execute('SELECT count(*) FROM refinement_jobs').fetchone()[0], 1)

    def test_new_source_invalidates_old_result(self):
        first = self.raw(); task = q.claim(self.repo, 'worker')
        self.raw('changed', first.natural_keys['recipe_id'])
        self.assertFalse(q.finish(self.repo, task['job_id'], 'worker', self.result(first)))
        self.assertIsNone(q.head(self.repo, first.natural_keys['recipe_id']))
        self.assertEqual(self.repo.connection.execute('SELECT state FROM refinement_jobs WHERE job_id=?', (task['job_id'],)).fetchone()[0], 'stale')

    def test_manual_version_remains_head_and_auto_result_becomes_candidate(self):
        first = self.raw(); rid = first.natural_keys['recipe_id']
        with self.repo.atomic():
            manual, _ = q.save_result(self.repo, first, self.result(first, 'human edit'), method='manual')
        task = q.claim(self.repo, 'worker')
        q.finish(self.repo, task['job_id'], 'worker', self.result(first))
        self.assertEqual(q.head(self.repo, rid)['revision'], manual.revision)
        versions = q.history(self.repo, rid)
        self.assertEqual(versions[0]['candidate'], 1)
        adopted = q.adopt(self.repo, rid, versions[0]['revision'])
        self.assertEqual(adopted['method'], 'manual')

    def test_bounded_retry_and_manual_retry(self):
        source = self.raw()
        for i in range(3):
            self.repo.connection.execute('UPDATE refinement_jobs SET next_at=0'); self.repo.connection.commit()
            task = q.claim(self.repo, 'worker')
            q.finish(self.repo, task['job_id'], 'worker', error=RuntimeError('api_key=NEVER_STORE_THIS'))
        task = dict(self.repo.connection.execute('SELECT * FROM refinement_jobs').fetchone())
        self.assertEqual(task['state'], 'failed')
        self.assertNotIn('NEVER_STORE_THIS', task['error'])
        with self.repo.atomic():
            q.enqueue(self.repo, source, force=True)
        self.assertIsNotNone(q.claim(self.repo, 'retry'))

    def test_restart_recovers_expired_lease(self):
        self.raw(); old = q.claim(self.repo, 'old', lease_seconds=-1)
        with self.open() as restarted:
            new = q.claim(restarted, 'new')
            self.assertEqual(new['job_id'], old['job_id'])
            self.assertEqual(new['attempts'], 2)
        self.assertFalse(q.heartbeat(self.repo, old['job_id'], 'old'))

    def test_multiple_workers_cannot_claim_same_job(self):
        self.raw()
        def consume(i):
            with self.open() as repo:
                return q.claim(repo, 'worker-' + str(i))
        with ThreadPoolExecutor(max_workers=4) as pool:
            tasks = list(pool.map(consume, range(4)))
        self.assertEqual(sum(t is not None for t in tasks), 1)

    def test_matching_existing_snapshot_is_recovered_without_generation(self):
        source = self.raw(); rid = source.natural_keys['recipe_id']
        self.repo.connection.execute('DELETE FROM refinement_jobs')
        self.repo.connection.execute('INSERT INTO refined_recipes(recipe_id,revision,refined_json,source_hash,created_at) VALUES(?,?,?,?,?)', (rid, 1, json.dumps(self.result(source)), q.raw_hash(source), '2026-01-01'))
        self.repo.connection.commit()
        with self.repo.atomic():
            task = q.enqueue(self.repo, source)
        self.assertEqual(task['state'], 'succeeded')
        self.assertIsNone(q.claim(self.repo, 'worker'))

    def test_archive_cancels_work(self):
        source = self.raw(); task = q.claim(self.repo, 'worker')
        with self.repo.atomic():
            self.repo.connection.execute("INSERT INTO recipe_metadata(recipe_id,category,tags_json,deleted_at,created_at,updated_at) VALUES(?,'','[]','deleted','now','now')", (source.natural_keys['recipe_id'],))
            q.cancel_for_recipe(self.repo, source.natural_keys['recipe_id'])
        self.assertFalse(q.finish(self.repo, task['job_id'], 'worker', self.result(source)))
        self.assertIsNone(q.claim(self.repo, 'next'))

    def test_invalid_output_is_not_published(self):
        self.raw(); task = q.claim(self.repo, 'worker')
        with self.assertRaises(ValueError):
            q.finish(self.repo, task['job_id'], 'worker', {'steps': []})
        self.assertEqual(self.repo.connection.execute("SELECT count(*) FROM assets WHERE asset_kind='refined'").fetchone()[0], 0)

    def test_concurrent_uploads_are_deduplicated(self):
        def upload(i):
            with self.open() as repo:
                return q.save_raw(repo, {'name': 'same', 'ingredients': ['a'], 'steps': ['cook']}).asset_id
        with ThreadPoolExecutor(max_workers=4) as pool:
            ids = list(pool.map(upload, range(4)))
        self.assertEqual(len(set(ids)), 1)

    def test_two_readers_share_the_same_active_refinement(self):
        source = self.raw(); task = q.claim(self.repo, 'worker')
        q.finish(self.repo, task['job_id'], 'worker', self.result(source))
        with self.open() as other:
            self.assertEqual(q.head(self.repo, source.natural_keys['recipe_id']), q.head(other, source.natural_keys['recipe_id']))

    def test_dry_run_does_not_enqueue_historical_entries(self):
        env = self.repo.put('recipe', {'recipe_id': 'old', 'raw': {'name': 'old'}}, natural_keys={'recipe_id': 'old'}, provenance=Provenance('legacy-import', '1'), gen_key='old', status='legacy')
        before = self.repo.connection.execute('SELECT count(*) FROM refinement_jobs').fetchone()[0]
        q.scan(self.repo)
        self.assertEqual(before, self.repo.connection.execute('SELECT count(*) FROM refinement_jobs').fetchone()[0])
        self.assertFalse(q.in_scope(self.repo, 'old'))

    def test_global_concurrency_limit_applies_across_worker_processes(self):
        self.raw('a'); self.raw('b'); self.raw('c')
        self.assertIsNotNone(q.claim(self.repo, 'one', max_running=2))
        with self.open() as other:
            self.assertIsNotNone(q.claim(other, 'two', max_running=2))
            self.assertIsNone(q.claim(other, 'three', max_running=2))

    def test_continuous_source_updates_only_latest_content_can_publish(self):
        first = self.raw('a'); task_a = q.claim(self.repo, 'a')
        second = self.raw('b', first.natural_keys['recipe_id']); task_b = q.claim(self.repo, 'b')
        latest = self.raw('c', first.natural_keys['recipe_id']); task_c = q.claim(self.repo, 'c')
        self.assertFalse(q.finish(self.repo, task_b['job_id'], 'b', self.result(second)))
        self.assertTrue(q.finish(self.repo, task_c['job_id'], 'c', self.result(latest, 'latest only')))
        self.assertFalse(q.finish(self.repo, task_a['job_id'], 'a', self.result(first)))
        self.assertEqual(q.head(self.repo, first.natural_keys['recipe_id'])['value']['steps'], ['latest only'])

    def test_editing_original_with_legacy_refinement_still_schedules_update(self):
        source = self.raw('old'); rid = source.natural_keys['recipe_id']
        payload = {**source.payload, 'refined': self.result(source, 'old historical result')}
        self.repo.put('recipe', payload, natural_keys={'recipe_id': rid}, provenance=Provenance('manual', '1'), gen_key='historical-embedded')
        updated = self.raw('new original', rid)
        self.assertEqual(q.status(self.repo, updated)['refinement_state'], 'pending')


if __name__ == '__main__':
    unittest.main()
