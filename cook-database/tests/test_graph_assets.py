import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from cook_data_core import SQLiteAssetRepository
from cook_data_core.models import Provenance
from backend import main


class GraphAssetTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.db, self.blobs = root / 'registry.sqlite3', root / 'assets'
        repo = SQLiteAssetRepository(self.db, self.blobs)
        provenance = Provenance('test', '1')
        repo.put('recipe', {'name': 'Example', 'raw': 'Example'}, natural_keys={'recipe_id': 'dish_example'}, provenance=provenance, gen_key='recipe')
        keys = {'recipe_id': 'dish_example', 'device_id': 'structured_graph'}
        self.first = repo.put('artifact', {'nodes': [{'label': 'Dish', 'key': 'example'}], 'revision_marker': 1}, natural_keys=keys, provenance=provenance, gen_key='graph-1')
        repo.put('artifact', {'nodes': [{'label': 'Dish', 'key': 'example'}], 'revision_marker': 2}, natural_keys=keys, provenance=provenance, gen_key='graph-2')
        repo.close()
        self.db_patch = patch.object(main, 'DB', self.db)
        self.blobs_patch = patch.object(main, 'BLOBS', self.blobs)
        self.db_patch.start()
        self.blobs_patch.start()
        self.client = TestClient(main.app)

    def tearDown(self):
        self.client.close()
        self.db_patch.stop()
        self.blobs_patch.stop()
        self.temp.cleanup()

    def test_graph_versions_and_historical_payload_are_read_only(self):
        before = self.client.get('/api/health').json()['asset_count']
        response = self.client.get('/api/recipes/dish_example/assets')
        self.assertEqual(response.status_code, 200)
        graphs = [v for v in response.json()['versions'] if v['category'] == 'structured_graph']
        self.assertEqual({v['revision'] for v in graphs}, {1, 2})
        response = self.client.get(f'/api/assets/artifact/{self.first.asset_id}', params={'revision': 1})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['payload']['revision_marker'], 1)
        self.assertEqual(self.client.get('/api/health').json()['asset_count'], before)

    def test_missing_recipe_asset_and_revision_return_404(self):
        for path in ('/api/recipes/missing/assets', '/api/assets/artifact/missing', f'/api/assets/artifact/{self.first.asset_id}?revision=999'):
            self.assertEqual(self.client.get(path).status_code, 404)
        self.assertEqual(self.client.get('/api/assets/unknown/missing').status_code, 422)

    def test_raw_recipe_save_persists_immediately_and_rejects_stale_edits(self):
        rows = self.client.get('/api/kb/records?layer=raw').json()['items']
        row = next(r for r in rows if r['recipe_id'] == 'dish_example')
        url = '/api/kb/records/' + row['key']
        body = {'base_revision': row['revision'], 'changes': {'raw_content': {'name': 'Updated', 'steps': ['cook']}, 'input_type': 'structured_json'}}
        response = self.client.patch(url, json=body)
        self.assertEqual(response.status_code, 200, response.text)
        saved = response.json()
        reread = self.client.get('/api/kb/records/' + saved['key']).json()
        self.assertEqual(reread['payload'], body['changes']['raw_content'])
        self.assertEqual(reread['summary']['name'], 'Updated')
        self.assertEqual(self.client.get(url).json()['payload'], 'Example')
        self.assertEqual(self.client.patch(url, json=body).status_code, 409)
        repo = SQLiteAssetRepository(self.db, self.blobs)
        self.assertEqual(repo.get('recipe', row['asset_id']).payload['raw'], body['changes']['raw_content'])
        self.assertEqual(repo.get('artifact', self.first.asset_id).payload['revision_marker'], 2)
        repo.close()

    def test_raw_invalid_and_deleted_recipe_edits_are_rejected(self):
        row = self.client.get('/api/kb/records?layer=raw').json()['items'][0]
        url = '/api/kb/records/' + row['key']
        for raw, mode in [('', 'text'), ([], 'structured_json'), ({}, 'structured_json')]:
            body = {'base_revision': row['revision'], 'changes': {'raw_content': raw, 'input_type': mode}}
            self.assertEqual(self.client.patch(url, json=body).status_code, 422)
        self.client.post('/api/recipes/dish_example/soft-delete', json={})
        body = {'base_revision': row['revision'], 'changes': {'raw_content': 'new', 'input_type': 'text'}}
        self.assertEqual(self.client.patch(url, json=body).status_code, 409)

    def test_graph_record_list_excludes_recipes_without_saved_graph(self):
        repo = SQLiteAssetRepository(self.db, self.blobs)
        repo.put('recipe', {'name': 'No graph', 'raw': 'No graph'}, natural_keys={'recipe_id': 'dish_no_graph'}, provenance=Provenance('test', '1'), gen_key='recipe-no-graph')
        repo.close()
        response = self.client.get('/api/kb/graph-records')
        self.assertEqual(response.status_code, 200)
        self.assertEqual([row['recipe_id'] for row in response.json()['items']], ['dish_example'])

    def test_catalog_keeps_separate_graph_assets_and_reads_only_the_selected_history(self):
        repo = SQLiteAssetRepository(self.db, self.blobs)
        repo.connection.execute("INSERT INTO business_membership VALUES('missing_recipe','core','explicit test scope')")
        repo.connection.commit()
        other = repo.put('artifact', {'nodes': [{'label': 'Dish', 'key': 'orphan'}], 'name': 'Orphan graph'}, natural_keys={'recipe_id': 'missing_recipe', 'category': 'graph'}, provenance=Provenance('test', '1'), gen_key='orphan')
        repo.put('artifact', {'payload': {'execution': {}}}, natural_keys={'recipe_id': 'dish_example', 'device_id': 'btbu_robot'}, provenance=Provenance('test', '1'), gen_key='device')
        repo.close()
        rows = self.client.get('/api/kb/graph-records').json()
        self.assertEqual(rows['total'], 2)
        self.assertEqual({r['asset_id'] for r in rows['items']}, {self.first.asset_id, other.asset_id})
        history = self.client.get('/api/kb/graph-versions', params={'asset_id': self.first.asset_id})
        self.assertEqual(history.status_code, 200)
        self.assertEqual([v['revision'] for v in history.json()['sources']], [2, 1])
        self.assertTrue(all(v['asset_id'] == self.first.asset_id for v in history.json()['sources']))
        filtered = self.client.get('/api/kb/graph-records', params={'q': 'Orphan', 'page_size': 1}).json()
        self.assertEqual(filtered['total'], 1)
        self.assertEqual(filtered['items'][0]['asset_id'], other.asset_id)

    def test_archives_empty_and_unsupported_graphs_are_excluded(self):
        repo = SQLiteAssetRepository(self.db, self.blobs)
        provenance = Provenance('test', '1')
        documents = [
            ({'nodes': [{'label': 'Dish', 'key': 'archive'}]}, {'source_variant': 'old'}),
            ({'original_file_base64': 'e30='}, {}),
            ({'nodes': []}, {}),
            ({'entities': [], 'relationships': []}, {}),
        ]
        for index, (payload, extra) in enumerate(documents):
            repo.put('artifact', payload, natural_keys={'recipe_id': f'old_{index}', 'category': 'graph', **extra}, provenance=provenance, gen_key=f'old-{index}')
        repo.close()
        result = self.client.get('/api/kb/graph-records').json()
        self.assertEqual(result['total'], 1)
        self.assertEqual(result['items'][0]['asset_id'], self.first.asset_id)


if __name__ == '__main__':
    unittest.main()
