import json
from pathlib import Path

import pytest
from jsonschema import ValidationError

from cooking.devices import btbu, midea
from cooking.devices.identity import identity_tag, validate_config
from cooking.devices.schemas import validate_btbu_execution
from cooking.infra.asset_store import AssetStore
from cooking.infra.registry import SQLiteAssetRepository
from cooking.compiler.pipeline import CompileResult
from cooking.compiler.canonicalize import to_canonical
from cooking.cdm.types import Provenance
from legacy_graph_helpers import contract_sample
from scripts.regenerate_btbu_execution_tags import regenerate, sha
from test_device_execution_schema import process


def test_config():
    cfg = json.loads(Path("config/identity_tags.json").read_text("utf8"))
    scope = json.loads(Path("config/scope_53.json").read_text("utf8"))
    first = ["dish_宫保鸡丁", "dish_青椒炒肉丝", "dish_酸辣土豆丝"]
    assert set(scope) == set(cfg["dishes"])
    assert len(scope) == 53
    for i, rid in enumerate(first + [r for r in scope if r not in first], 1):
        assert identity_tag(rid) == f"88.528.909/chufang.001.002.{i:03}"
    with pytest.raises(ValueError, match="dish_test"):
        identity_tag("dish_test")
    cfg["dishes"][first[0]] = "002"
    with pytest.raises(ValueError):
        validate_config(cfg, scope)
    del cfg["dishes"][first[0]]
    with pytest.raises(ValueError):
        validate_config(cfg, scope)


def test_translation():
    p = process("加热")
    result = btbu.translate(p)
    assert result["tag"] == identity_tag(p["dish_id"])
    assert "tag" not in midea.translate(p)
    p["dish_id"] = "dish_test"
    assert btbu.translate(p, tag=result["tag"])["tag"] == result["tag"]
    with pytest.raises(ValidationError):
        btbu.translate(p, tag="invalid")
    del result["tag"]
    with pytest.raises(ValidationError):
        validate_btbu_execution(result)


def test_regeneration(tmp_path, monkeypatch):
    path, root = tmp_path / "db", tmp_path / "assets"
    doc = contract_sample()
    rid = "dish_宫保鸡丁"
    doc = json.loads(json.dumps(doc, ensure_ascii=False).replace(doc["dish"]["dish_id"], rid))
    doc["dish"]["name"] = "宫保鸡丁"
    canonical = to_canonical(doc, Provenance("test", [], "sha256:test"))
    with SQLiteAssetRepository(path, root) as repo:
        AssetStore(repo).save_compile_result(CompileResult("ok", "complete", canonical=canonical))
        from cooking.domain.assets.envelope import Provenance as Origin
        repo.put("artifact", {"payload": {"calls": []}, "schema_version": "1.0"},
                 natural_keys={"recipe_id": rid, "device_id": "btbu_robot"},
                 provenance=Origin("adapter", "2.0"), gen_key="old")
    before = sha(path)
    assert regenerate(path, root, expected=1)["plan"][0]["action"] == "regenerate"
    assert sha(path) == before
    with monkeypatch.context() as patch:
        def fail(*args, **kwargs):
            raise ValueError("injected")
        patch.setattr("scripts.regenerate_btbu_execution_tags.validate_btbu_execution", fail)
        with pytest.raises(ValueError, match="injected"):
            regenerate(path, root, apply=True, expected=1)
        assert sha(path) == before
        failure = next(tmp_path.rglob("failure.json"))
        for name in json.loads(failure.read_text("utf8"))["uncommitted_files"]:
            assert Path(name).is_relative_to(root.resolve())
            Path(name).unlink()
    item = regenerate(path, root, apply=True, expected=1)["final"][0]
    assert item["valid"] == [2] and item["history"][0]["status"] == "legacy"
    assert item["history"][1]["tag"] == identity_tag(rid)
    after = sha(path)
    assert regenerate(path, root, apply=True, expected=1)["plan"][0]["action"] == "skip(already_tagged)"
    assert sha(path) == after
