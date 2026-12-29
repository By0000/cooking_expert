"""Explicit test doubles for pipeline outputs; no real LLM calls are made."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from cook_data_core import refinement as q
from cook_data_core.registry import SQLiteAssetRepository
from cooking.recipes.refinement_worker import execute


class RefinementIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.db, self.blobs = self.root / 'registry.sqlite3', self.root / 'assets'
        self.raw = {'name': 'Test only', 'ingredients': ['potato 100g'], 'steps': ['cook']}
        with SQLiteAssetRepository(self.db, self.blobs):
            pass

    def tearDown(self):
        self.temp.cleanup()

    def processor(self, **kwargs):
        return {'recipe': {'dish_id': kwargs['recipe_id'], 'name': 'Test only', 'ingredients': [{'name': 'potato', 'amount': 100, 'unit': 'g'}], 'steps': ['cook at 180 C for 60 seconds']}}

    def test_expert_save_returns_before_worker_and_worker_persists_refinement(self):
        from apps.api import main
        with patch.object(main, 'DB', self.db), patch.object(main, 'BLOBS', self.blobs), TestClient(main.app) as client:
            response = client.post('/api/jobs', json={'raw_content': self.raw, 'input_type': 'structured_json'})
            self.assertEqual(response.status_code, 202, response.text)
            result = response.json()['result']
            rid = result['recipe_id']
            self.assertEqual(client.get(f'/api/refinement/recipes/{rid}').json()['refinement_state'], 'pending')
            self.assertTrue(execute(self.db, self.blobs, processor=self.processor))
            state = client.get(f'/api/refinement/recipes/{rid}').json()
            self.assertEqual(state['refinement_state'], 'succeeded')
            self.assertEqual(client.get(f'/api/recipes/{rid}').json()['layers']['refined']['steps'], ['cook at 180 C for 60 seconds'])

    def test_management_save_batch_and_two_apps_read_same_result(self):
        import sys
        sys.path.insert(0, str(Path(__file__).resolve().parents[4] / 'cook-database'))
        from backend import main as management
        from apps.api import main as expert
        with patch.object(management, 'DB', self.db), patch.object(management, 'BLOBS', self.blobs), patch.object(expert, 'DB', self.db), patch.object(expert, 'BLOBS', self.blobs):
            with TestClient(management.app) as client, TestClient(expert.app) as other:
                ids = []
                for i in range(3):
                    response = client.post('/api/jobs', json={'raw_content': {**self.raw, 'batch': i}, 'input_type': 'structured_json'})
                    result = client.get('/api/jobs/' + response.json()['job_id']).json()['result']
                    ids.append(result['recipe_id'])
                with SQLiteAssetRepository(self.db, self.blobs) as repo:
                    self.assertEqual(repo.connection.execute("SELECT count(*) FROM refinement_jobs WHERE state='pending'").fetchone()[0], 3)
                for rid in ids:
                    execute(self.db, self.blobs, processor=self.processor)
                    self.assertEqual(client.get(f'/api/refinement/recipes/{rid}').json(), other.get(f'/api/refinement/recipes/{rid}').json())

    def test_worker_failure_is_retryable_and_raw_stays_queryable(self):
        with SQLiteAssetRepository(self.db, self.blobs) as repo:
            source = q.save_raw(repo, self.raw)
        def fail(**kwargs):
            raise RuntimeError('secret-api-key-do-not-record')
        execute(self.db, self.blobs, processor=fail)
        with SQLiteAssetRepository(self.db, self.blobs) as repo:
            self.assertEqual(repo.get('recipe', source.asset_id).payload['raw'], self.raw)
            task = dict(repo.connection.execute('SELECT * FROM refinement_jobs').fetchone())
            self.assertEqual(task['state'], 'pending')
            self.assertNotIn('secret-api-key', task['error'])

    def test_invalid_worker_result_creates_no_active_refinement(self):
        with SQLiteAssetRepository(self.db, self.blobs) as repo:
            source = q.save_raw(repo, self.raw)
        execute(self.db, self.blobs, processor=lambda **_: {'recipe': {'dish_id': 'wrong-id'}})
        with SQLiteAssetRepository(self.db, self.blobs) as repo:
            self.assertIsNone(q.head(repo, source.natural_keys['recipe_id']))

    def test_original_pipeline_and_prompts_are_used_with_explicit_fake_provider(self):
        from cooking.llm.gateway import LLMGateway
        class TestProvider:
            """TEST DOUBLE: deterministic responses, never a real model."""
            calls = []
            def complete(self, **kwargs):
                self.calls.append(kwargs)
                index = len(self.calls)
                if index == 1:
                    return json.dumps({'name': 'Test only', 'ingredients': [{'name': 'potato', 'amount': 100, 'unit': 'g', 'category': 'ingredient'}], 'steps': ['cook over high heat']})
                if index == 2:
                    return json.dumps({'task_category': ['temperature'], 'need_processing': True})
                return 'Cook potato at 180 C for 60 seconds'
        provider = TestProvider()
        config = {'routing': {stage: 'test' for stage in ('standardize', 'classify', 'refine')}, 'providers': {'test': {'model': 'explicit-test-double'}}}
        gateway = LLMGateway(providers={'test': provider}, config=config, secrets={'llm': {'providers': {'test': {'api_key': 'test-only'}}}})
        with SQLiteAssetRepository(self.db, self.blobs) as repo:
            source = q.save_raw(repo, self.raw)
        with patch('cooking.llm.gateway._default_gateway', gateway):
            execute(self.db, self.blobs)
        self.assertEqual(len(provider.calls), 3)
        with SQLiteAssetRepository(self.db, self.blobs) as repo:
            saved = q.head(repo, source.natural_keys['recipe_id'])
            self.assertEqual(saved['value']['steps'], ['Cook potato at 180 C for 60 seconds'])
            self.assertEqual(saved['value']['_refine_report'][0]['applied_task'], 'temperature')
            self.assertIn('explicit-test-double', saved['model_json'])
            self.assertIsNone(repo.latest_for_recipe(source.natural_keys['recipe_id'])['process'])


if __name__ == '__main__':
    unittest.main()
