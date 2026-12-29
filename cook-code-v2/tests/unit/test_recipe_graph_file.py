from copy import deepcopy
from dataclasses import replace
import json
import time

import pytest
from fastapi.testclient import TestClient

from cooking.cdm.canonical import canonical_dict
from cooking.cdm.types import Provenance as CompilerProvenance
from cooking.compiler.canonicalize import to_canonical
from cooking.compiler.pipeline import CompileResult
from cooking.domain.assets.envelope import Provenance
from cooking.graph.store import asset_ref, save_graph_file, valid_graph_file, validate_graph_file, GraphFileError
from cooking.graph.legacy_json import validate_legacy_graph_json
from cooking.infra.canonical import make_gen_key
from cooking.infra.registry.sqlite import _asset_id, SQLiteAssetRepository
from cooking.infra.asset_store import AssetStore
from legacy_graph_helpers import contract_sample
from phase1_helpers import business, RAW


def state(repo):
    db = repo.connection
    return dict(rows={t: [tuple(r) for r in db.execute(f'SELECT * FROM {t} ORDER BY rowid')]
                      for t in ('assets', 'revisions', 'generations', 'edges', 'graph_projections')},
                files={p.relative_to(repo.blob_root).as_posix(): p.read_bytes()
                       for p in repo.blob_root.rglob('*') if p.is_file()})


@pytest.fixture
def compiled(tmp_path, monkeypatch):
    from apps.api import main
    repo = SQLiteAssetRepository(tmp_path / 'registry.sqlite3', tmp_path / 'assets')
    store = AssetStore(repo)
    canonical = to_canonical(contract_sample(), CompilerProvenance('test', [], 'sha256:fixture'))
    result = CompileResult('ok', 'complete', canonical=canonical)
    monkeypatch.setattr(main, '_store', lambda: AssetStore(SQLiteAssetRepository(repo.database, repo.blob_root)))
    yield repo, store, result, TestClient(main.app)
    repo.close()


def test_compile_persists_graph_and_reuses_it(compiled):
    repo, store, result, client = compiled
    saved = store.save_compile_result(result)
    rid = saved.recipe_id
    graph = valid_graph_file(repo, rid)
    assert graph.asset_id == f'artifact:{rid}:structured_graph'
    assert graph.payload == repo.get('recipe', saved.recipe.asset_id).payload['graph_json']
    assert validate_legacy_graph_json(graph.payload) == []
    assert graph.revision.status == 'valid' and graph.revision.schema_name == 'artifact'
    assert graph.natural_keys == dict(recipe_id=rid, category='structured_graph')
    assert graph.provenance.generator_id == 'recipe-graph-exporter' and graph.provenance.generator_version == '1.0'
    source = graph.provenance.inputs[0]
    assert (source.asset_id, source.revision, source.content_hash) == (saved.recipe.asset_id, saved.recipe.revision, saved.recipe.content_hash)
    expected = make_gen_key('artifact', [saved.recipe], generator=dict(id='recipe-graph-exporter', version='1.0'),
                            schema=dict(name='legacy-graph', version='1.0'), params=dict(category='structured_graph'), config_digest=None)
    assert graph.revision.gen_key == expected
    assert repo.connection.execute("SELECT count(*) FROM edges WHERE edge_kind='recipe_to_graph'").fetchone()[0] == 1
    assert next(v for v in store.asset_versions(rid) if v['kind'] == 'artifact')['category'] == 'structured_graph'
    before = state(repo)
    assert store.save_compile_result(result).status == 'HIT'
    assert state(repo) == before
    assert client.get(f'/api/recipes/{rid}/graph/layered').json()['graph_asset'] == dict(asset_id=graph.asset_id, revision=1)
    assert client.get(f'/api/recipes/{rid}/graph.json').json() == graph.payload


def test_recompile_supersedes_only_previous_graph_version(compiled):
    repo, store, result, _ = compiled
    rid = store.save_compile_result(result).recipe_id
    changed = contract_sample()
    first = next(iter(changed['steps'].values()))[0]
    first['name'] += '并人工检查'
    canonical = to_canonical(changed, CompilerProvenance('test', [], 'sha256:changed'))
    assert store.save_compile_result(replace(result, canonical=canonical)).status == 'MISS'
    aid = f'artifact:{rid}:structured_graph'
    assert [(repo.get('artifact', aid, r.revision).revision.status) for r in repo.revisions('artifact', aid)] == ['legacy', 'valid']
    assert repo.connection.execute('SELECT hit_eligible FROM revisions WHERE asset_id=? AND revision=1', (aid,)).fetchone()[0] == 0


def test_graph_file_read_priority_over_embedded_document(compiled):
    repo, store, result, client = compiled
    rid = store.save_compile_result(result).recipe_id
    old = valid_graph_file(repo, rid)
    document = deepcopy(old.payload)
    document['dish']['name'] = '独立图谱名称'
    new = repo.put('artifact', document, natural_keys=old.natural_keys, provenance=old.provenance, gen_key='independent-fixture')
    repo.mark_superseded(asset_ref(old), new)
    before = state(repo)
    assert client.get(f'/api/recipes/{rid}/graph.json').json() == document
    assert client.get(f'/api/recipes/{rid}/graph/layered').json()['graph_asset']['revision'] == 2
    assert state(repo) == before


def test_generate_missing_hit_invalid_and_legacy(compiled):
    repo, store, result, client = compiled
    rid = result.canonical.recipe_id
    payload = dict(name=result.canonical.name, canonical=canonical_dict(result.canonical))
    repo.put('recipe', payload, natural_keys=dict(recipe_id=rid), provenance=Provenance('fixture', '1'), gen_key='fixture')
    path = f'/api/recipes/{rid}/graph/generate'
    before = state(repo)
    assert client.get(f'/api/recipes/{rid}/graph/layered').json()['graph_asset'] is None
    assert state(repo) == before
    generated = client.post(path, json={})
    assert generated.status_code == 200 and generated.json()['status'] == 'MISS' and generated.json()['created']
    before = state(repo)
    assert client.post(path, json={}).json()['status'] == 'HIT'
    assert state(repo) == before
    assert not before['rows']['graph_projections']
    assert client.post('/api/recipes/absent/graph/generate', json={}).status_code == 404
    repo.put('recipe', dict(canonical={}), natural_keys=dict(recipe_id='dish_invalid'), provenance=Provenance('fixture', '1'), gen_key='invalid')
    before = state(repo)
    invalid = client.post('/api/recipes/dish_invalid/graph/generate', json={})
    assert invalid.status_code == 409 and invalid.json()['detail']['errors']
    assert state(repo) == before
    repo.put('recipe', payload, natural_keys=dict(recipe_id='dish_legacy'), provenance=Provenance('fixture', '1'), gen_key='legacy', status='legacy', hit_eligible=False)
    before = state(repo)
    assert client.post('/api/recipes/dish_legacy/graph/generate', json={}).json()['status'] == 'LEGACY'
    assert state(repo) == before


@pytest.mark.parametrize('failure', ['graph', 'process'])
def test_save_failure_leaves_no_assets_or_blobs(compiled, monkeypatch, failure):
    repo, store, result, _ = compiled
    before = state(repo)
    original = repo.put
    def put(kind, *args, **kwargs):
        ref = original(kind, *args, **kwargs)
        if kind == ('artifact' if failure == 'graph' else 'process'):
            raise RuntimeError('controlled storage failure after write')
        return ref
    monkeypatch.setattr(repo, 'put', put)
    with pytest.raises(RuntimeError): store.save_compile_result(result)
    assert state(repo) == before


def test_graph_failure_after_refine_keeps_snapshot(business, monkeypatch):
    store, service, _, _ = business
    import cooking.infra.asset_store as module
    def fail(*args, **kwargs): raise ValueError('controlled graph error')
    monkeypatch.setattr(module, 'save_graph_file', fail)
    with pytest.raises(ValueError): service.compile(raw_content=RAW)
    assert store.repository.connection.execute('SELECT count(*) FROM refined_recipes').fetchone()[0] == 1
    assert not state(store.repository)['rows']['assets'] and not state(store.repository)['files']


def test_asset_identity_priority_unchanged(monkeypatch):
    from cook_data_core import registry as sqlite
    monkeypatch.setattr(sqlite, 'new_id', lambda: 'fixed')
    assert _asset_id('artifact', dict(recipe_id='dish_x', category='structured_graph')) == 'artifact:dish_x:structured_graph'
    assert _asset_id('artifact', dict(recipe_id='dish_x', device_id='d', category='structured_graph')) == 'artifact:dish_x:d'
    assert _asset_id('recipe', dict(recipe_id='dish_x', category='structured_graph')) == 'recipe:dish_x'
    assert _asset_id('artifact', {}) == 'artifact:fixed'
    assert _asset_id('artifact', dict(video_id='v')) == 'artifact:v'
    keys = dict(recipe_id='dish_x', source_variant='old', device_id='d', category='structured_graph')
    from cooking.infra.canonical import content_hash
    assert _asset_id('artifact', keys) == 'artifact:legacy:' + content_hash(keys).split(':')[1]


def test_jobs_save_source_and_queue_refinement_without_generating_downstream(business, monkeypatch):
    from apps.api import main
    store, _, _, _ = business
    monkeypatch.setattr(main, '_store', lambda: AssetStore(SQLiteAssetRepository(store.repository.database, store.repository.blob_root)))
    c = TestClient(main.app)
    submitted = c.post('/api/jobs', json=dict(raw_content=RAW)).json()
    jid = submitted['job_id']
    for _ in range(100):
        job = c.get(f'/api/jobs/{jid}').json()
        if job['status'] in ('failed', 'complete'): break
        time.sleep(.02)
    assert job['status'] == 'complete', job
    output = job['result']; assert output['status'] == 'ok'
    rid = output['recipe_id']
    events = c.get(f'/api/jobs/{jid}/events').text
    assert 'event: complete' in events and '"stage": "process"' not in events
    assert c.get(f'/api/refinement/recipes/{rid}').json()['refinement_state'] == 'pending'
    assert store.repository.latest_for_recipe(rid)['process'] is None
    assert store.repository.latest_for_recipe(rid)['recipe'].payload['raw'] == RAW


def test_historical_backfill_is_readable_but_new_writes_remain_strict(compiled):
    from legacy_graph_helpers import historical
    repo, store, _, client = compiled
    document = historical('冬笋炒肉丝')
    rid = document['dish']['dish_id']
    with pytest.raises(GraphFileError): validate_graph_file(document, rid)
    validate_graph_file(document, rid, historical=True)
    canonical = to_canonical(document, CompilerProvenance('legacy-import', [], 'sha256:old'))
    before = state(repo)
    with pytest.raises(GraphFileError): store.save_compile_result(CompileResult('ok', 'complete', canonical=canonical))
    assert state(repo) == before
    repo.put('recipe', dict(canonical=canonical_dict(canonical)), natural_keys=dict(recipe_id=rid),
             provenance=Provenance('legacy-import', 'v2.10'), gen_key='old')
    before_document = client.get(f'/api/recipes/{rid}/graph.json').json()
    before_svg = client.get(f'/api/recipes/{rid}/graph/layered').json()['svg']
    response = client.post(f'/api/recipes/{rid}/graph/generate', json={})
    assert response.status_code == 200, response.text
    info = response.json()
    assert info['status'] == 'MISS' and info['validation_profile'] == 'historical'
    assert info['strict_errors'] and info['warnings'] and info['tolerances']
    assert valid_graph_file(repo, rid).payload == before_document
    assert client.get(f'/api/recipes/{rid}/graph.json').json() == before_document
    assert client.get(f'/api/recipes/{rid}/graph/layered').json()['svg'] == before_svg
    before = state(repo)
    assert client.post(f'/api/recipes/{rid}/graph/generate', json={}).json()['status'] == 'HIT'
    assert state(repo) == before
    env = valid_graph_file(repo, rid)
    damaged = deepcopy(env.payload); damaged['dish']['dish_id'] = 'dish_wrong_owner'
    new = repo.put('artifact', damaged, natural_keys=env.natural_keys, provenance=env.provenance, gen_key='bad-file')
    repo.mark_superseded(asset_ref(env), new)
    before = state(repo)
    assert client.post(f'/api/recipes/{rid}/graph/generate', json={}).status_code == 409
    assert client.get(f'/api/recipes/{rid}/graph.json').status_code == 409
    assert state(repo) == before


def test_old_edges_constraint_upgrade_preserves_rows_indexes_and_triggers(tmp_path):
    import sqlite3
    from pathlib import Path
    path = tmp_path / 'old.sqlite3'
    ddl = Path('src/cooking/infra/registry/schema.sql').read_text(encoding='utf8').replace(
        ", 'recipe_to_graph'", '')
    with sqlite3.connect(path) as db:
        db.executescript(ddl)
        db.execute("INSERT INTO edges(rowid,src_asset_id,src_revision,dst_asset_id,dst_revision,edge_kind,created_at) VALUES(17,'recipe:x',1,'process:x',1,'recipe_to_process','original')")
        db.execute('CREATE TRIGGER edge_probe AFTER INSERT ON edges BEGIN SELECT 1; END')
        before = db.execute('SELECT rowid,* FROM edges').fetchall()
    with SQLiteAssetRepository(path, tmp_path / 'assets') as repo:
        db = repo.connection
        assert [tuple(r) for r in db.execute('SELECT rowid,* FROM edges')] == before
        assert db.execute("SELECT 1 FROM sqlite_master WHERE name='edge_probe'").fetchone()
        assert db.execute("SELECT 1 FROM sqlite_master WHERE name='ix_edges_dst'").fetchone()
        db.execute("INSERT INTO edges VALUES('recipe:x',1,'artifact:x',1,'recipe_to_graph','new')")
        db.commit()
        assert db.execute('PRAGMA integrity_check').fetchone()[0] == 'ok'
