from copy import deepcopy
import json

import pytest

from cooking.cdm.types import Provenance
from cooking.compiler import pipeline
from cooking.compiler.canonicalize import to_canonical
from cooking.graph.legacy_json import (
    to_legacy_graph_json, validate_legacy_graph_json, serialize_legacy_graph_json, _validator, historical_graph_tolerances,
)
from cooking.infra.asset_store import AssetStore
from cooking.infra.registry import SQLiteAssetRepository
from legacy_graph_helpers import JSON_ROOT, contract_sample
from phase1_helpers import business, RAW

FILES = sorted(JSON_ROOT.glob("dish_*_graph.json"))


def test_historical_inventory_is_exactly_53():
    assert len(FILES) == 53


@pytest.mark.parametrize("path", FILES, ids=lambda path: path.stem)
def test_historical_schema_and_strict_semantics(path):
    document = json.loads(path.read_text(encoding="utf-8-sig"))
    before = deepcopy(document)
    assert list(_validator().iter_errors(document)) == []
    assert validate_legacy_graph_json(document, historical=True) == []
    strict_errors = validate_legacy_graph_json(document)
    assert bool(strict_errors) == (path.stem != "dish_韭菜花炒肉_graph")
    tolerances = historical_graph_tolerances(document)
    assert bool(tolerances) == bool(strict_errors)
    assert all(len(item['examples']) <= 3 for item in tolerances)
    assert document == before


def test_roundtrip_preserves_all_business_fields_and_order():
    original = contract_sample()
    canonical = to_canonical(original, Provenance("fixture", [], "sha256:fixture"))
    document = to_legacy_graph_json(canonical)
    assert document == original
    assert validate_legacy_graph_json(document) == []
    assert list(document)[:6] == ["dish", "ingredients", "tags", "phases", "abstracts", "steps"]
    assert json.loads(serialize_legacy_graph_json(document)) == original
    assert "宫保鸡丁" in serialize_legacy_graph_json(document)
    canonical_dict = __import__("cooking.cdm.canonical", fromlist=["canonical_dict"]).canonical_dict(canonical)
    assert to_legacy_graph_json(canonical_dict) == document
    noisy = deepcopy(original)
    next(iter(noisy["steps"].values()))[0]["_source_ref"] = "internal"
    assert to_legacy_graph_json(noisy) == document


@pytest.mark.parametrize("mode", ["phase", "abstract", "key", "internal", "cross", "self", "cycle", "state", "tag", "extra", "blank", "id"])
def test_invalid_contract_is_rejected(mode):
    document = contract_sample()
    key = next(iter(document["steps"]))
    step = document["steps"][key][0]
    if mode == "phase": document["phases"].pop()
    elif mode == "abstract": document["abstracts"]["4"] = [{"name": "未知"}]
    elif mode == "key": document["steps"]["wrong"] = document["steps"].pop(key)
    elif mode == "internal": step["input_state"]["_source"] = "internal"
    elif mode == "cross": step["depends_on"] = ["other/s0"]
    elif mode == "self": step["depends_on"] = [step["step_id"]]
    elif mode == "cycle":
        clone = deepcopy(step); clone["step_id"] = "s1"; clone["depends_on"] = ["s0"]
        step["depends_on"] = ["s1"]; document["steps"][key] = [step, clone]
    elif mode == "state": del step["output_state"]["produced_in"]
    elif mode == "tag": document["tags"][0]["dimension"] = " "
    elif mode == "extra": document["unexpected"] = 1
    elif mode == "blank": step["input_state"]["name"] = ""
    elif mode == "id": step["step_id"] = "s9"
    assert validate_legacy_graph_json(document)


def test_equipment_dimension_and_historical_empty_output_warning():
    document = contract_sample()
    document["tags"].append({"dimension": "设备", "value": "机械臂"})
    assert validate_legacy_graph_json(document) == []
    next(iter(document["steps"].values()))[0]["output_state"]["name"] = ""
    assert validate_legacy_graph_json(document)
    assert validate_legacy_graph_json(document, historical=True) == []


def test_invalid_assembly_goes_to_review_and_cannot_be_persisted(monkeypatch, tmp_path):
    sample = contract_sample()
    refined = {"dish_id": sample["dish"]["dish_id"], "name": sample["dish"]["name"], "ingredients": sample["ingredients"], "steps": ["处理食材"]}
    structured = {key: sample[key] for key in ("tags", "phases", "abstracts", "steps")}
    invalid = deepcopy(sample); invalid["phases"].pop()
    monkeypatch.setattr(pipeline, "assemble_final_json", lambda *_: invalid)
    provenance = Provenance("test", [], "sha256:source")
    result = pipeline._finalize_result(refined, structured, [], provenance)
    assert result.status == "pending_review" and result.stage == "validate"
    assert result.canonical is None and result.final_json is None
    assert result.review["status"] == "pending_review"
    with SQLiteAssetRepository(tmp_path / "registry.sqlite3", tmp_path / "assets") as repository:
        with pytest.raises(ValueError): AssetStore(repository).save_compile_result(result)
        assert repository.connection.execute("SELECT count(*) FROM assets").fetchone()[0] == 0
    monkeypatch.setattr(pipeline, "assemble_final_json", lambda *_: sample)
    result = pipeline._finalize_result(refined, structured, [], provenance)
    assert result.status == "ok", result.diagnostics
    with SQLiteAssetRepository(tmp_path / "valid.sqlite3", tmp_path / "valid-assets") as repository:
        store = AssetStore(repository)
        store.save_compile_result(result)
        payload = repository.latest_for_recipe(result.canonical.recipe_id)["recipe"].payload
        assert payload["graph_json"] == sample
        assert validate_legacy_graph_json(payload["graph_json"]) == []
        count = repository.connection.execute("SELECT count(*) FROM revisions").fetchone()[0]
        assert store.save_compile_result(result).status == "HIT"
        assert repository.connection.execute("SELECT count(*) FROM revisions").fetchone()[0] == count


def test_scripted_llm_compile_rejects_invalid_final_json_before_asset_save(business, monkeypatch):
    store, recipes, reviews, fake = business
    assemble = pipeline.assemble_final_json
    def invalid(*args):
        result = assemble(*args)
        result['phases'].pop()
        return result
    with monkeypatch.context() as scoped:
        scoped.setattr(pipeline, 'assemble_final_json', invalid)
        outcome = recipes.compile(raw_content=RAW)
    assert outcome['status'] == 'pending_review'
    assert store.repository.connection.execute("SELECT count(*) FROM assets").fetchone()[0] == 0
    assert fake.call_log
    outcome = recipes.compile(raw_content=RAW)
    assert outcome['status'] == 'MISS'
    assert validate_legacy_graph_json(store.repository.latest_for_recipe(outcome['recipe_id'])['recipe'].payload['graph_json']) == []


def test_review_resume_uses_same_strict_gate_before_asset_save(business, monkeypatch):
    store, _, _, _ = business
    from cooking.compiler.review.queue import review_record
    prepared = pipeline.prepare_refined_recipe(raw_content=RAW, input_type='structured_json')
    structured = pipeline.structure_recipe(prepared['recipe'])
    review = review_record(prepared['recipe']['dish_id'], prepared['recipe'], structured, [], prepared['provenance'])
    review['status'] = 'resolved'
    assemble = pipeline.assemble_final_json
    def invalid(*args):
        document = assemble(*args)
        document['phases'][0]['description'] = '历史描述不允许用于新写入'
        return document
    monkeypatch.setattr(pipeline, 'assemble_final_json', invalid)
    result = pipeline.resume_from_review(review)
    assert result.status == 'pending_review' and result.review['status'] == 'pending_review'
    assert result.canonical is None and result.final_json is None
    with pytest.raises(ValueError): store.save_compile_result(result)
    assert store.repository.connection.execute('SELECT count(*) FROM assets').fetchone()[0] == 0


@pytest.mark.parametrize('mode', ['missing', 'extra', 'identity', 'phase_count', 'phase_empty', 'abstract', 'step_group', 'step_empty', 'step_id', 'step_name', 'cross', 'cycle', 'input_empty', 'internal'])
def test_historical_profile_retains_hard_errors(mode):
    document = contract_sample()
    key = next(iter(document['steps']))
    step = document['steps'][key][0]
    if mode == 'missing': del step['output_state']['produced_in']
    elif mode == 'extra': document['unknown'] = 1
    elif mode == 'identity': document['dish']['dish_id'] = 'other'
    elif mode == 'phase_count': document['phases'].pop()
    elif mode == 'phase_empty': document['phases'][0]['name'] = ' '
    elif mode == 'abstract': document['abstracts']['4'] = [{'name': '未知'}]
    elif mode == 'step_group': document['steps']['wrong'] = document['steps'].pop(key)
    elif mode == 'step_empty': document['steps'][key] = []
    elif mode == 'step_id': step['step_id'] = 's99'
    elif mode == 'step_name': step['name'] = ' '
    elif mode == 'cross': step['depends_on'] = ['other/s0']
    elif mode == 'cycle':
        other = deepcopy(step); other['step_id'] = 's1'; other['depends_on'] = ['s0']
        step['depends_on'] = ['s1']; document['steps'][key] = [step, other]
    elif mode == 'input_empty': step['input_state']['name'] = ''
    elif mode == 'internal': step['_internal'] = True
    assert validate_legacy_graph_json(document, historical=True)
