from concurrent.futures import ThreadPoolExecutor
import json

import pytest

from cooking.devices.identity import identity_tag
from cooking.devices.service import build_execution
from cooking.devices.schemas import validate_btbu_execution
from cooking.domain.assets.envelope import Provenance
from cooking.infra.asset_store import AssetStore
from cooking.infra.registry import SQLiteAssetRepository
from cooking.compiler.canonicalize import to_canonical
from cooking.compiler.pipeline import CompileResult
from cooking.cdm.types import Provenance as CompilerProvenance
from legacy_graph_helpers import contract_sample


def seed(repo, rid, *, status='valid', variant=False):
    return repo.put('recipe', dict(recipe_id=rid, name=rid),
        natural_keys=dict(recipe_id=rid, **({'source_variant':'old'} if variant else {})),
        provenance=Provenance('fixture', '1'), gen_key=f'seed:{rid}:{len(repo.revisions("recipe", "recipe:" + rid))}',
        status=status, hit_eligible=status=='valid')


def compiled(rid='dish_腐竹炒肉片'):
    document = contract_sample()
    old = document['dish']['dish_id']
    document = json.loads(json.dumps(document, ensure_ascii=False).replace(old, rid))
    document['dish']['name'] = rid.removeprefix('dish_')
    return CompileResult('ok', 'complete', canonical=to_canonical(document, CompilerProvenance('test', [], 'sha256:test')))


@pytest.fixture
def repo(tmp_path):
    with SQLiteAssetRepository(tmp_path/'registry.sqlite3', tmp_path/'assets') as repository:
        yield repository


def ledger(repo):
    return [tuple(r) for r in repo.connection.execute('SELECT recipe_id,code,created_at FROM recipe_identity_tags ORDER BY code')]


def files(repo):
    return {str(p):p.read_bytes() for p in repo.blob_root.rglob('*') if p.is_file()}


def test_allocation_stable_across_revisions_restart_and_retirement(repo):
    seed(repo, 'dish_first')
    assert identity_tag('dish_first', repository=repo).endswith('.054')
    before = ledger(repo)
    seed(repo, 'dish_first')
    assert repo.ensure_identity_code('dish_first') == '054' and ledger(repo) == before
    seed(repo, 'dish_second')
    assert repo.ensure_identity_code('dish_second') == '055'
    path, root = repo.database, repo.blob_root
    with SQLiteAssetRepository(path, root) as reopened:
        assert reopened.ensure_identity_code('dish_first') == '054'
        seed(reopened, 'dish_first', status='legacy')
        with pytest.raises(ValueError, match='dish_first'): identity_tag('dish_first', repository=reopened)
        seed(reopened, 'dish_third')
        assert reopened.ensure_identity_code('dish_third') == '056'
        seed(reopened, 'dish_first')
        assert reopened.ensure_identity_code('dish_first') == '054'


def test_static_resolver_never_inserts_dynamic_rows(repo):
    from cooking.scope import RECIPE_IDS
    for rid in RECIPE_IDS:
        assert identity_tag(rid, repository=repo) == identity_tag(rid)
    assert ledger(repo) == []
    with pytest.raises(ValueError, match='dish_test'): identity_tag('dish_test')


@pytest.mark.parametrize('kind', ['missing', 'legacy', 'deleted', 'variant', 'allocated_deleted'])
def test_ineligible_recipe_never_allocates_or_releases_code(repo, kind):
    rid = 'dish_test'
    if kind != 'missing':
        seed(repo, rid, status='legacy' if kind=='legacy' else 'valid', variant=kind=='variant')
    if kind in ('deleted', 'allocated_deleted'):
        if kind == 'allocated_deleted': assert repo.ensure_identity_code(rid) == '054'
        repo.connection.execute("INSERT INTO recipe_metadata(recipe_id,category,tags_json,deleted_at,deleted_reason,created_at,updated_at) VALUES(?,'','[]','deleted','','now','now')", (rid,))
        repo.connection.commit()
    before = ledger(repo)
    with pytest.raises(ValueError, match='dish_test / btbu_robot'): identity_tag(rid, repository=repo)
    assert ledger(repo) == before


def test_exhaustion_is_explicit_and_does_not_write(repo):
    seed(repo, 'dish_limit')
    repo.connection.execute("INSERT INTO recipe_identity_tags VALUES('retired','999','original')")
    repo.connection.commit()
    before, blobs = ledger(repo), files(repo)
    with pytest.raises(ValueError, match='标识编号已用尽.*dish_limit / btbu_robot'):
        identity_tag('dish_limit', repository=repo)
    assert ledger(repo) == before and files(repo) == blobs


def test_concurrent_allocations_are_unique_and_same_recipe_idempotent(repo):
    ids = ['dish_first', 'dish_second', 'dish_third']
    for rid in ids: seed(repo, rid)
    def allocate(rid):
        with SQLiteAssetRepository(repo.database, repo.blob_root) as connection:
            return rid, connection.ensure_identity_code(rid)
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(allocate, ids * 3))
    assert len(ledger(repo)) == 3
    mapping = {rid:code for rid,code,_ in ledger(repo)}
    assert set(mapping.values()) == {'054','055','056'}
    assert all(mapping[rid] == code for rid,code in results)


def test_successful_compile_allocates_but_hit_does_not_allocate(repo):
    store = AssetStore(repo)
    result = compiled()
    first = store.save_compile_result(result)
    assert first.status == 'MISS' and ledger(repo)[0][:2] == (result.canonical.recipe_id, '054')
    before = ledger(repo)
    assert store.save_compile_result(result).status == 'HIT' and ledger(repo) == before
    assert repo.latest_for_recipe(first.recipe_id)['process'] and repo.get('artifact', f'artifact:{first.recipe_id}:structured_graph')
    repo.connection.execute('DELETE FROM recipe_identity_tags')  # Simulate an existing pre-V2-22 valid asset.
    repo.connection.commit()
    assert store.save_compile_result(result).status == 'HIT' and ledger(repo) == []


def test_failed_compile_rolls_back_allocation_and_blobs(repo, monkeypatch):
    def fail(*args, **kwargs): raise RuntimeError('controlled process failure')
    monkeypatch.setattr('cooking.infra.asset_store.build_process', fail)
    with pytest.raises(RuntimeError): AssetStore(repo).save_compile_result(compiled())
    assert ledger(repo) == [] and not files(repo)
    assert repo.connection.execute('SELECT count(*) FROM assets').fetchone()[0] == 0


@pytest.mark.parametrize('failure', ['translate', 'put'])
def test_lazy_execution_failure_rolls_back_new_code_and_blob(repo, monkeypatch, failure):
    store = AssetStore(repo)
    saved = store.save_compile_result(compiled())
    # Simulate a pre-V2-22 valid recipe that has no allocation yet.
    repo.connection.execute('DELETE FROM recipe_identity_tags')
    repo.connection.commit()
    before = files(repo)
    original = repo.put
    if failure == 'translate':
        def fail(*args, **kwargs): raise ValueError('controlled translation failure')
        monkeypatch.setattr('cooking.devices.service.translate_btbu', fail)
    else:
        def put(kind, *args, **kwargs):
            ref = original(kind, *args, **kwargs)
            if kind == 'artifact': raise ValueError('controlled failure after blob write')
            return ref
        monkeypatch.setattr(repo, 'put', put)
    with repo.atomic():
        with pytest.raises(ValueError):
            build_execution(store, store.get_layers(saved.recipe_id)['process'], recipe_ref=saved.recipe, device_id='btbu_robot')
        assert ledger(repo) == []  # Even a caller that catches the error cannot commit an orphan code.
    assert files(repo) == before


def test_new_recipe_execution_hit_versions_and_other_devices(repo):
    store = AssetStore(repo)
    saved = store.save_compile_result(compiled())
    proc = store.get_layers(saved.recipe_id)['process']
    result = build_execution(store, proc, recipe_ref=saved.recipe, device_id='btbu_robot')
    assert result.status == 'MISS' and result.artifact.revision == 1
    assert result.payload['schema_version'] == '1.1'
    assert result.payload['payload']['tag'] == '88.528.909/chufang.001.002.054'
    validate_btbu_execution(result.payload['payload'])
    assert repo.get('artifact', result.artifact.asset_id).provenance.generator_version == '2.1'
    before = files(repo)
    assert build_execution(store, proc, recipe_ref=saved.recipe, device_id='btbu_robot').status == 'HIT'
    assert files(repo) == before
    for device in ['midea_steam_roast', 'openfire_household']:
        output = build_execution(store, proc, recipe_ref=saved.recipe, device_id=device)
        assert output.status == 'MISS' and 'tag' not in output.payload['payload']


def test_deleted_static_recipe_cannot_generate_even_with_existing_code(repo):
    store = AssetStore(repo)
    saved = store.save_compile_result(compiled('dish_冬笋炒肉丝'))
    from cooking.recipes.service import RecipeService
    RecipeService(store).update_metadata(saved.recipe_id, deleted=True)
    before = files(repo)
    with pytest.raises(ValueError, match='已删除'):
        build_execution(store, store.get_layers(saved.recipe_id)['process'], recipe_ref=saved.recipe, device_id='btbu_robot')
    assert ledger(repo) == [] and files(repo) == before
