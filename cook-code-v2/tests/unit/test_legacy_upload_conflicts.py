from copy import deepcopy
import json

import pytest
from fastapi.testclient import TestClient

from cooking.compiler import pipeline
from cooking.domain.assets.envelope import Provenance
from cooking.graph.store import valid_graph_file
from cooking.infra.asset_store import AssetStore
from cooking.infra.registry import SQLiteAssetRepository
from cooking.recipes.service import RecipeOperationError
from cooking.recipes.refined_store import save_refined_snapshot
from phase1_helpers import business, RAW
from compiler_legacy.test_pipeline_integration import STANDARDIZE_RESPONSE


LEGACY_NAMES = ['宫保鸡丁', '番茄炒鸡蛋', '联调验证鸡肉土豆炖菜20261028B', '西红柿炒鸡蛋', '酸辣土豆丝', '青椒炒肉丝']


def input_recipe(fake, name):
    standard = json.loads(STANDARDIZE_RESPONSE)
    standard['name'] = name
    fake.register('standardize', json.dumps(standard, ensure_ascii=False))
    return {**deepcopy(RAW), 'name': name}


def seed_legacy(repo, recipe_id, name):
    return repo.put('recipe', dict(recipe_id=recipe_id, name=name, original_text='历史原文'),
                    natural_keys=dict(recipe_id=recipe_id), provenance=Provenance('legacy-import', 'v2.10'),
                    gen_key='legacy:' + recipe_id, status='legacy', hit_eligible=False)


def state(repo):
    return dict(rows={table: [tuple(row) for row in repo.connection.execute(f'SELECT * FROM {table} ORDER BY rowid')]
                      for table in ('assets', 'revisions', 'generations', 'edges', 'graph_projections', 'refined_recipes')},
                files={str(p): p.read_bytes() for p in repo.blob_root.rglob('*') if p.is_file()})


def old_record(repo, ref):
    row = repo.connection.execute('SELECT * FROM revisions WHERE asset_id=? AND revision=?', (ref.asset_id, ref.revision)).fetchone()
    blob = repo.connection.execute('SELECT blob_path FROM revisions WHERE asset_id=? AND revision=?', (ref.asset_id, ref.revision)).fetchone()[0]
    return tuple(row), (repo.blob_root / blob).read_bytes()


def test_unlisted_legacy_name_is_not_read_or_compared_during_upload(business, monkeypatch):
    store, service, _, fake = business
    repo = store.repository
    old = seed_legacy(repo, '33', '青椒炒里脊')
    raw = input_recipe(fake, '青椒炒里脊')
    rid = 'dish_' + raw['name']
    # Failed attempts already left snapshots; uploading must append rather than clean them.
    for _ in range(2):
        save_refined_snapshot(repo, rid, {'name': raw['name']}, {}, 'sha256:failed-attempt')
    before = old_record(repo, old)
    assert any(row['recipe_id'] == '33' for row in store.list_recipes())
    original_get, original_check = repo.get, store.check
    def get(kind, asset_id, *args, **kwargs):
        assert asset_id != 'recipe:33', 'upload must filter legacy before reading its blob'
        return original_get(kind, asset_id, *args, **kwargs)
    def check(recipe_id, **kwargs):
        assert recipe_id != '33', 'upload must not check legacy generation keys'
        return original_check(recipe_id, **kwargs)
    monkeypatch.setattr(repo, 'get', get)
    monkeypatch.setattr(store, 'check', check)
    import cooking.infra.asset_store as module
    original_request = module._request_content
    def request_content(value):
        assert value.get('recipe_id') != '33'
        return original_request(value)
    monkeypatch.setattr(module, '_request_content', request_content)
    saved = service.compile(raw_content=raw)
    assert saved['status'] == 'MISS' and saved['recipe_id'] == rid and saved['revision'] == 1
    assert saved['refined_revision'] == 3
    assert valid_graph_file(repo, rid).revision.revision == 1
    assert repo.latest_for_recipe(rid)['process'].revision.status == 'valid'
    assert old_record(repo, old) == before


@pytest.mark.parametrize('name', LEGACY_NAMES)
def test_scoped_legacy_upload_appends_valid_revision_and_preserves_archive(business, monkeypatch, name):
    store, service, _, fake = business
    repo = store.repository
    raw = input_recipe(fake, name)
    rid = 'dish_' + name
    old = seed_legacy(repo, rid, name)
    # A numeric legacy alias must not block activation of the scoped identity either.
    alias = seed_legacy(repo, '0', name)
    archive = repo.put('artifact', dict(category='structured_graph', original='历史图谱原文'),
        natural_keys=dict(recipe_id=rid, source_variant='original-graph'), provenance=Provenance('legacy-import', 'v2.10'),
        gen_key='archive:' + rid, status='legacy', hit_eligible=False)
    before = [old_record(repo, ref) for ref in (old, alias, archive)]
    saved = service.compile(raw_content=raw)
    assert saved['status'] == 'MISS' and saved['recipe_id'] == rid and saved['revision'] == 2
    assert repo.get('recipe', old.asset_id, 2).revision.status == 'valid'
    assert [old_record(repo, ref) for ref in (old, alias, archive)] == before
    assert repo.latest_for_recipe(rid)['process'].revision.revision == 1
    assert repo.latest_for_recipe(rid)['process'].revision.status == 'valid'
    graph = valid_graph_file(repo, rid)
    assert graph.asset_id == f'artifact:{rid}:structured_graph' and graph.revision.revision == 1
    assert store.check(rid).status == 'HIT'
    from apps.api import main
    monkeypatch.setattr(main, '_store', lambda: AssetStore(SQLiteAssetRepository(repo.database, repo.blob_root)))
    client = TestClient(main.app)
    for endpoint in ('process', 'graph.json', 'graph/layered'):
        assert client.get(f'/api/recipes/{rid}/{endpoint}').status_code == 200
    snapshot = state(repo)
    assert client.post(f'/api/recipes/{rid}/graph/generate', json={}).json()['status'] == 'HIT'
    assert service.compile(raw_content=raw)['status'] == 'HIT'
    assert state(repo) == snapshot


def test_valid_conflict_same_source_reuse_and_deleted_name_policy(business):
    store, service, _, fake = business
    raw = input_recipe(fake, '现行上传菜谱')
    first = service.compile(raw_content=raw)
    before = state(store.repository)
    assert service.compile(raw_content=raw)['status'] == 'HIT'
    assert state(store.repository) == before
    different = {**raw, 'steps': ['不同原始内容']}
    result = pipeline.compile_recipe(raw_content=different, input_type='structured_json')
    outcome = service.persist_compile_result(result, raw_content=different)
    assert outcome['status'] == 'duplicate_conflict'
    assert state(store.repository) == before
    # Also retain name-based conflict checks when the candidate has a different ID.
    other = pipeline.compile_recipe(raw_content=different, input_type='structured_json', recipe_id='dish_another_identity')
    assert service.persist_compile_result(other, raw_content=different)['status'] == 'duplicate_conflict'
    assert state(store.repository) == before
    service.update_metadata(first['recipe_id'], deleted=True)
    before = state(store.repository)
    with pytest.raises(RecipeOperationError) as error:
        service.compile(raw_content=raw)
    assert error.value.code == 'recipe_deleted' and state(store.repository) == before


def test_unlisted_same_identity_legacy_is_still_protected(business):
    store, service, _, fake = business
    name = '端到端联调测试菜20261028土豆胡萝卜炖鸡'
    raw = input_recipe(fake, name)
    rid = 'dish_' + name
    old = seed_legacy(store.repository, rid, name)
    before = state(store.repository)
    result = pipeline.compile_recipe(raw_content=raw, input_type='structured_json')
    outcome = service.persist_compile_result(result, raw_content=raw)
    assert outcome['status'] == 'duplicate_conflict'
    assert old_record(store.repository, old)[0] and state(store.repository) == before
