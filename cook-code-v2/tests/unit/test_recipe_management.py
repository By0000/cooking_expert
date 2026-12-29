import copy
from dataclasses import replace
import json

import pytest

from cooking.compiler import pipeline
from cooking.infra.asset_store import DuplicateRecipeConflict
from cooking.recipes.service import RecipeOperationError
from cooking.infra.canonical import content_hash
from cooking.compiler.stages.adapt import adapt
from phase1_helpers import RAW, business, pending_result


def counts(store):
    return [store.repository.connection.execute("SELECT count(*) FROM " + table).fetchone()[0]
            for table in ("assets", "revisions", "edges", "graph_projections")]


def test_layers_identity_edits_and_duplicate_policy(business):
    store, recipes, _, fake = business
    first = recipes.compile(raw_content=RAW)
    rid = first["recipe_id"]
    assert first["status"] == "MISS"
    layers = recipes.detail(rid)["layers"]
    assert all(layers[k] for k in ("raw", "refined", "canonical", "process"))
    before = counts(store)
    assert recipes.compile(raw_content=RAW)["status"] == "HIT"
    assert counts(store) == before
    raw2 = {**RAW, "steps": ["新原始做法"]}
    assert recipes.compile(raw_content=raw2)["status"] == "duplicate_conflict"
    assert counts(store) == before
    edited = recipes.compile(raw_content=raw2, target_recipe_id=rid)
    assert edited["recipe_id"] == rid and edited["revision"] == 2
    refined = copy.deepcopy(recipes.detail(rid)["layers"]["refined"])
    refined["name"] = "改名但编号不变"
    start = len(fake.call_log)
    output = recipes.compile(target_recipe_id=rid, edit_layer="refined", refined={"name": refined["name"]})
    assert output["recipe_id"] == rid and output["revision"] == 3
    assert set(c["task"] for c in fake.call_log[start:]) == {"structure"}
    assert recipes.detail(rid)["layers"]["raw"] == raw2
    assert recipes.detail(rid)["layers"]["canonical"]["name"] == refined["name"]


def test_metadata_lifecycle_is_separate_from_freshness(business):
    store, recipes, _, _ = business
    rid = recipes.compile(raw_content=RAW)["recipe_id"]
    before = counts(store)
    recipes.update_metadata(rid, category="实验菜", tags=[" 快手 ", "快手", "午餐"])
    row = recipes.list_recipes(category="实验菜", tag="快手", asset_state="valid", freshness="current")[0]
    assert row["tags"] == ["快手", "午餐"]
    assert recipes.list_recipes(asset_state="HIT") == []
    recipes.update_metadata(rid, deleted=True)
    assert recipes.list_recipes() == []
    assert recipes.detail(rid)["deleted"]
    assert recipes.list_recipes(include_deleted=True)[0]["asset_state"] == "deleted"
    with pytest.raises(RecipeOperationError):
        recipes.compile(raw_content=RAW, target_recipe_id=rid)
    recipes.update_metadata(rid, deleted=False)
    assert recipes.list_recipes()[0]["asset_state"] == "valid"
    assert counts(store) == before


def test_compiler_rename_override_and_text_sources(business):
    _, recipes, _, fake = business
    result = pipeline.compile_recipe(raw_content=RAW, input_type="structured_json", recipe_id="dish_preserved")
    assert result.status == "ok" and result.refined
    assert result.refined["dish_id"] == result.canonical.recipe_id == "dish_preserved"
    assert all(key.startswith("dish_preserved_ph") for key in result.final_json["steps"])
    for kind, filename, body in [("text", "午餐.txt", "青椒切丝后炒制"), ("markdown", "晚餐.md", "# 青椒炒肉\n切配炒制装盘")]:
        result = pipeline.compile_recipe(raw_content=body, input_type=kind, source_ref=filename)
        assert result.status == "ok" and result.canonical.provenance.source_hash == content_hash(body)
        assert adapt(raw_content=body, input_type=kind, source_ref=filename).hint_name == filename.rsplit('.', 1)[0]


def test_agent_and_api_share_pending_persistence(business, monkeypatch):
    store, recipes, reviews, fake = business
    from cooking.agent import service as agent_module
    from apps.api import main
    from fastapi.testclient import TestClient
    result = pending_result(fake, monkeypatch)
    monkeypatch.setattr(agent_module, "compile_recipe", lambda **kw: result)
    monkeypatch.setattr(pipeline, "compile_recipe", lambda **kw: result)
    monkeypatch.setattr(pipeline, "run_from_refined", lambda *args, **kw: result)
    # Services close their store; use a separate connection to the same isolated data.
    from cooking.infra.asset_store import AssetStore
    from cooking.infra.registry.sqlite import SQLiteAssetRepository
    def factory():
        return AssetStore(SQLiteAssetRepository(store.repository.database, store.repository.blob_root))
    monkeypatch.setattr(main, "_store", factory)
    agent = agent_module.AgentService(factory, gateway=object())
    output = agent._execute({"tool": "compile_recipe", "recipe": RAW})
    assert output["status"] == "pending_review" and output["review_id"]
    client = TestClient(main.app)
    response = client.post('/api/recipes', json={"raw_content": RAW})
    assert response.status_code == 200 and response.json()["review_id"]
    assert len(reviews.list_reviews()["reviews"]) == 2
    assert client.post('/api/recipes', json={"raw_content": RAW, "file_path": "secrets.toml"}).status_code == 422
    assert client.get('/api/recipes/not-found').status_code == 404
    assert client.get('/api/reviews/not-found').status_code == 404


def test_refined_without_provenance_and_legacy_ids_are_blocked(business):
    store, recipes, _, _ = business
    result = pipeline.compile_recipe(raw_content=RAW, input_type="structured_json")
    result = replace(result, refined=None)
    store.save_compile_result(result, raw_content=RAW)
    with pytest.raises(RecipeOperationError, match="没有历史细化层"):
        recipes.refined_input(result.canonical.recipe_id, {"name": "新名"})


def test_asset_pair_rolls_back_on_process_failure(business, monkeypatch):
    store, recipes, _, _ = business
    result = pipeline.compile_recipe(raw_content=RAW, input_type="structured_json")
    before = counts(store)
    def broken(*args, **kwargs):
        raise RuntimeError("simulated process persistence failure")
    monkeypatch.setattr('cooking.infra.asset_store.build_process', broken)
    result = replace(result, standard_process=None, process_metadata=None)
    with pytest.raises(RuntimeError):
        recipes.save_compiled_result(result, raw_content=RAW)
    assert counts(store) == before


def test_named_identity_reuse_does_not_replace_other_recipe_id(business):
    store, recipes, _, _ = business
    result = pipeline.compile_recipe(raw_content=RAW, input_type='structured_json', recipe_id='dish_existing')
    saved = recipes.save_compiled_result(result, raw_content=RAW)
    candidate = pipeline.compile_recipe(raw_content=RAW, input_type='structured_json')
    before = counts(store)
    duplicate = recipes.save_compiled_result(candidate, raw_content=RAW)
    assert duplicate['status'] == 'HIT' and duplicate['recipe_id'] == saved['recipe_id']
    assert counts(store) == before


def test_new_import_cannot_reuse_deleted_recipe(business):
    _, recipes, _, _ = business
    rid = recipes.compile(raw_content=RAW)['recipe_id']
    recipes.update_metadata(rid, deleted=True)
    with pytest.raises(RecipeOperationError):
        recipes.compile(raw_content=RAW)


def test_exact_source_retry_reuses_before_model_request(business, monkeypatch):
    store, recipes, _, fake = business
    first = recipes.compile(raw_content=RAW)
    before = counts(store)
    calls = len(fake.call_log)
    def unexpected(**kwargs):
        raise AssertionError("identical valid source must not compile again")
    monkeypatch.setattr(pipeline, 'compile_recipe', unexpected)
    monkeypatch.setattr(pipeline, 'prepare_refined_recipe', unexpected)
    result = recipes.compile(raw_content=RAW, source_name='same-content-new-name.json')
    assert result['status'] == 'HIT' and result['recipe_id'] == first['recipe_id']
    assert len(fake.call_log) == calls and counts(store) == before
    with pytest.raises(AssertionError):
        recipes.compile(raw_content={**RAW, 'steps': ['different input must compile']})
