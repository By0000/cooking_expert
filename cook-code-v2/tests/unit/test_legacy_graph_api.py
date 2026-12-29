import base64
from copy import deepcopy
import json
from urllib.parse import quote

import pytest
from fastapi.testclient import TestClient

from apps.api import main
from cooking.cdm.types import Provenance as CompilerProvenance
from cooking.compiler.canonicalize import to_canonical
from cooking.compiler.pipeline import CompileResult
from cooking.domain.assets.envelope import Provenance
from cooking.graph.legacy_source import authoritative_legacy_graph
from cooking.infra.asset_store import AssetStore
from cooking.infra.registry import SQLiteAssetRepository
from legacy_graph_helpers import contract_sample, historical


def put_archive(store, document, path):
    payload = {"category": "structured_graph", "source": {"path": path},
               "original_file_base64": base64.b64encode(json.dumps(document, ensure_ascii=False).encode()).decode()}
    return store.repository.put("artifact", payload, natural_keys={"recipe_id": document["dish"]["dish_id"], "source_variant": path},
                                provenance=Provenance("legacy-import", "v2.10", metadata={"path": path}), gen_key="archive:" + path, status="legacy", hit_eligible=False)


@pytest.fixture
def isolated(tmp_path, monkeypatch):
    database, blobs = tmp_path / "registry.sqlite3", tmp_path / "assets"
    monkeypatch.setattr(main, "_store", lambda: AssetStore(SQLiteAssetRepository(database, blobs)))
    with SQLiteAssetRepository(database, blobs) as repository:
        store = AssetStore(repository)
        document = historical()
        rid = document["dish"]["dish_id"]
        repository.put("recipe", {"recipe_id": rid, "name": document["dish"]["name"]}, natural_keys={"recipe_id": rid}, provenance=Provenance("legacy-import", "v2.10"), gen_key="legacy:" + rid, status="legacy", hit_eligible=False)
        put_archive(store, contract_sample(), "CulinaryMaster/src/mock/pipeline/sample.json")
        put_archive(store, document, f"20260707-cooking-v3/Auto_Recipe/data/graph_data/json/{rid}_graph.json")
    return TestClient(main.app), database, blobs


def test_legacy_download_is_exact_authority_and_render_reports_tolerances(isolated):
    client, database, blobs = isolated
    document = historical(); rid = document["dish"]["dish_id"]
    response = client.get(f"/api/recipes/{rid}/graph.json")
    assert response.status_code == 200 and response.json() == document
    assert 'charset=utf-8' in response.headers['content-type']
    assert quote(rid + '_graph.json', safe='') in response.headers['content-disposition']
    response = client.get(f"/api/recipes/{rid}/graph/layered")
    assert response.status_code == 200
    body = response.json()
    assert body['source'] == 'legacy' and body['profile'] == 'historical'
    assert body['svg'].startswith('<svg')
    assert {item['code']: item['count'] for item in body['tolerances']} == {'depends_on_self': 3}
    assert len(body['warnings']) == 1
    with SQLiteAssetRepository(database, blobs) as repository:
        selected = authoritative_legacy_graph(AssetStore(repository), rid)
        assert '/graph_data/json/' in selected['path']
        assert selected['document'] == document  # Never silently select the clean mock copy.


def test_compiled_json_svg_missing_and_read_idempotence(isolated):
    client, database, blobs = isolated
    source = contract_sample()
    source = json.loads(json.dumps(source, ensure_ascii=False).replace(source["dish"]["dish_id"], "dish_test_graph"))
    canonical = to_canonical(source, CompilerProvenance("test", [], "sha256:test"))
    with SQLiteAssetRepository(database, blobs) as repository:
        AssetStore(repository).save_compile_result(CompileResult("ok", "complete", canonical=canonical))
        repository.put("recipe", {"name": "缺图谱", "recipe_id": "dish_missing"}, natural_keys={"recipe_id": "dish_missing"}, provenance=Provenance("test", "1"), gen_key="missing", status="legacy", hit_eligible=False)
        before = repository.connection.execute('SELECT count(*) FROM revisions').fetchone()[0]
    for _ in range(2):
        result = client.get('/api/recipes/dish_test_graph/graph/layered')
        assert result.status_code == 200, result.text
        assert result.json()['source'] == 'compiled'
        assert result.json()['profile'] == 'historical' and result.json()['tolerances'] == []
        assert result.json()['svg'].startswith('<svg') and 'L4 具体步骤' in result.json()['svg']
        assert client.get('/api/recipes/dish_test_graph/graph.json').json() == source
    assert client.get('/api/recipes/dish_missing/graph/layered').status_code == 409
    assert client.get('/api/recipes/absent/graph.json').status_code == 404
    with SQLiteAssetRepository(database, blobs) as repository:
        assert repository.connection.execute('SELECT count(*) FROM revisions').fetchone()[0] == before


def test_old_revision_without_graph_json_is_not_backfilled(isolated):
    client, database, blobs = isolated
    source = contract_sample()
    canonical = to_canonical(source, CompilerProvenance("test", [], "sha256:test"))
    from cooking.cdm.canonical import canonical_dict
    with SQLiteAssetRepository(database, blobs) as repository:
        repository.put('recipe', {'canonical': canonical_dict(canonical)}, natural_keys={'recipe_id': canonical.recipe_id}, provenance=Provenance('test', '1'), gen_key='valid-fixture')
        before = repository.connection.execute('SELECT count(*) FROM revisions').fetchone()[0]
    # The existing legacy identity is now valid; latest canonical is exported in memory only.
    assert client.get(f'/api/recipes/{canonical.recipe_id}/graph.json').json() == source
    with SQLiteAssetRepository(database, blobs) as repository:
        assert 'graph_json' not in repository.latest_for_recipe(canonical.recipe_id)['recipe'].payload
        assert repository.connection.execute('SELECT count(*) FROM revisions').fetchone()[0] == before


def test_valid_import_also_uses_historical_read_profile_without_repair(isolated):
    client, database, blobs = isolated
    source = historical('冬笋炒肉丝')
    from cooking.cdm.canonical import canonical_dict
    canonical = to_canonical(source, CompilerProvenance('legacy-import', [], 'sha256:historical'))
    with SQLiteAssetRepository(database, blobs) as repository:
        repository.put('recipe', {'canonical': canonical_dict(canonical)}, natural_keys={'recipe_id': canonical.recipe_id}, provenance=Provenance('legacy-import', 'v2.10'), gen_key='historical-valid')
        before = repository.connection.execute('SELECT count(*) FROM revisions').fetchone()[0]
    response = client.get(f'/api/recipes/{canonical.recipe_id}/graph/layered')
    assert response.status_code == 200, response.text
    body = response.json()
    assert body['source'] == 'compiled' and body['profile'] == 'historical'
    assert {item['code']: item['count'] for item in body['tolerances']} == {'phase_definition': 3, 'state_category': 1}
    assert client.get(f'/api/recipes/{canonical.recipe_id}/graph.json').json() == source
    with SQLiteAssetRepository(database, blobs) as repository:
        assert 'graph_json' not in repository.latest_for_recipe(canonical.recipe_id)['recipe'].payload
        assert repository.connection.execute('SELECT count(*) FROM revisions').fetchone()[0] == before


@pytest.mark.parametrize('mode', ['groups', 'dish_type', 'document_type'])
def test_historical_hard_errors_and_recipe_ownership_still_return_409(isolated, mode):
    client, database, blobs = isolated
    source = contract_sample()
    document = {**source, 'steps': {}} if mode == 'groups' else {**source, 'dish': 'invalid'} if mode == 'dish_type' else ['invalid']
    with SQLiteAssetRepository(database, blobs) as repository:
        repository.put('recipe', {'graph_json': document}, natural_keys={'recipe_id': 'dish_invalid_graph'}, provenance=Provenance('test', '1'), gen_key='invalid')
    for suffix in ('/graph/layered', '/graph.json'):
        response = client.get('/api/recipes/dish_invalid_graph' + suffix)
        assert response.status_code == 409
        assert response.json()['detail']['errors']
