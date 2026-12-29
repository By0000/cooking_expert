import copy
import json
import time

import pytest
from fastapi.testclient import TestClient

from cooking.compiler import pipeline
from cooking.recipes.refined_store import latest_refined, save_refined_snapshot
from phase1_helpers import business, RAW, pending_result


def test_refine_snapshot_commits_before_structure_and_appends(business, monkeypatch):
    store, service, _, _ = business
    original = pipeline.run_from_refined
    observed = []
    def run(value, **kwargs):
        snapshot = latest_refined(store.repository, value['dish_id'])
        assert snapshot['refined']['steps'] == value['steps']
        assert [stage['stage'] for stage in snapshot['provenance']['stages']] == ['adapt', 'standardize', 'refine']
        observed.append(snapshot['revision'])
        return original(value, **kwargs)
    monkeypatch.setattr(pipeline, 'run_from_refined', run)
    first = service.refine_and_compile(raw_content=RAW)
    assert first['refined_revision'] == 1
    second = service.refine_and_compile(raw_content=RAW, target_recipe_id=first['recipe_id'])
    assert second['refined_revision'] == 2 and observed == [1, 2]
    assert service.detail(first['recipe_id'])['layers']['refined']
    assert service.detail(first['recipe_id'])['refined_snapshot']['revision'] == 2


@pytest.mark.parametrize('mode', ['exception', 'pending'])
def test_downstream_failure_keeps_snapshot_queryable(business, monkeypatch, mode):
    store, service, _, fake = business
    pending = pending_result(fake, monkeypatch)
    def continuation(*args, **kwargs):
        if mode == 'exception': raise RuntimeError('structure failed')
        return pending
    monkeypatch.setattr(pipeline, 'run_from_refined', continuation)
    result = service.refine_and_compile(raw_content=RAW)
    snapshot = store.repository.connection.execute('SELECT recipe_id FROM refined_recipes').fetchone()
    assert result['refined_revision'] == 1
    assert result['status'] == ('failed' if mode == 'exception' else 'pending_review')
    from apps.api import main
    from cooking.infra.asset_store import AssetStore
    from cooking.infra.registry import SQLiteAssetRepository
    monkeypatch.setattr(main, '_store', lambda: AssetStore(SQLiteAssetRepository(store.repository.database, store.repository.blob_root)))
    response = TestClient(main.app).get(f'/api/recipes/{snapshot[0]}/refined')
    assert response.status_code == 200 and response.json()['revision'] == 1
    assert store.repository.connection.execute('SELECT count(*) FROM assets').fetchone()[0] == 0


def test_snapshot_failure_stops_structure(business, monkeypatch):
    _, service, _, _ = business
    import cooking.recipes.service as module
    def fail(*args, **kwargs): raise RuntimeError('snapshot unavailable')
    monkeypatch.setattr(module, 'save_refined_snapshot', fail)
    monkeypatch.setattr(pipeline, 'run_from_refined', lambda *args, **kwargs: pytest.fail('must not continue without snapshot'))
    with pytest.raises(RuntimeError): service.refine_and_compile(raw_content=RAW)


def test_async_refine_sse_and_missing_raw(business, monkeypatch):
    store, service, _, _ = business
    first = service.refine_and_compile(raw_content=RAW)
    from apps.api import main
    from cooking.infra.asset_store import AssetStore
    from cooking.infra.registry import SQLiteAssetRepository
    monkeypatch.setattr(main, '_store', lambda: AssetStore(SQLiteAssetRepository(store.repository.database, store.repository.blob_root)))
    client = TestClient(main.app)
    rid = first['recipe_id']
    response = client.post(f'/api/recipes/{rid}/refine', json={})
    assert response.status_code == 202
    job_id = response.json()['job_id']
    for _ in range(100):
        result = client.get(f'/api/jobs/{job_id}').json()
        if result['status'] in {'failed', 'complete'}: break
        time.sleep(.02)
    assert result['status'] == 'complete', result
    events = client.get(f'/api/jobs/{job_id}/events').text
    assert 'event: complete' in events
    # Matching existing refinement is recovered through the durable shared queue.
    assert client.get(f'/api/refinement/recipes/{rid}').json()['refinement_state'] == 'succeeded'
    assert client.get(f'/api/recipes/{rid}/refined').status_code == 200
    envelope = store.repository.latest_for_recipe(rid)['recipe']
    payload = copy.deepcopy(envelope.payload); payload['raw'] = None
    from cooking.domain.assets.envelope import Provenance
    store.repository.put('recipe', payload, natural_keys={'recipe_id': rid}, provenance=Provenance('test','1'), gen_key='no-raw')
    assert client.post(f'/api/recipes/{rid}/refine', json={}).status_code == 409
