import hashlib
import json
from pathlib import Path

import pytest

import cooking.compiler.json_utils as json_utils


ROOT = Path(__file__).resolve().parents[2]
GOLDEN = ROOT / "tests" / "golden"
TESTS = ROOT / "tests"
BASELINE = GOLDEN / "baseline"


def test_v2_0_204_file_manifest_integrity():
    manifest = json.loads((BASELINE / "baseline.manifest.json").read_text(encoding="utf-8"))
    entries = manifest["files"]
    assert len(entries) == manifest["count"] == 204
    assert sum(item["bytes"] for item in entries) == manifest["total_bytes"] == 1458308
    for item in entries:
        path = BASELINE / Path(item["path"])
        content = path.read_bytes()
        assert len(content) == item["bytes"], item["path"]
        assert hashlib.sha256(content).hexdigest() == item["sha256"], item["path"]


def test_device_golden_47_dishes_match_frozen_graph_hashes():
    manifest = json.loads((BASELINE / "baseline.manifest.json").read_text(encoding="utf-8"))
    device_bytes = (GOLDEN / "device-golden-dishes.json").read_bytes()
    assert hashlib.sha256(device_bytes).hexdigest() == manifest["device_golden_dishes_sha256"]
    dishes = json.loads(device_bytes)["dishes"]
    assert len(dishes) == 47
    compiler_dir = BASELINE / "compiler"
    for dish in dishes:
        path = compiler_dir / f"{dish['dish_id']}_graph.json"
        assert hashlib.sha256(path.read_bytes()).hexdigest() == dish["source_graph_sha256"], dish["dish_id"]


def test_gm01_post_device_fields_are_not_redefined_as_compiler_output():
    files = sorted((BASELINE / "compiler").glob("dish_*_graph.json"))
    assert len(files) == 53
    assert sum("device_type" in json.loads(path.read_text(encoding="utf-8")) for path in files) == 46


def test_gm01b_manifest_has_no_machine_specific_source_resolution():
    manifest = json.loads((GOLDEN / "samples.json").read_text(encoding="utf-8"))
    assert len(manifest["samples"]) == 10
    for sample in manifest["samples"]:
        assert "source" not in sample
        assert sample["replay_mode"] in {"not_run", "controlled_fixture_unit_test_only"}
        replay_input = sample["replay_input"]
        references = ([] if replay_input is None else [replay_input]) + (sample["recorded_responses"] or [])
        for reference in references:
            path = (TESTS / reference).resolve()
            assert path.is_relative_to(TESTS.resolve())
            assert path.is_file(), sample["id"]


def test_recovered_malformed_response_fixture_is_frozen_and_rejected(monkeypatch):
    path = TESTS / "fixtures" / "llm" / "malformed-response.json"
    content = path.read_bytes()
    assert hashlib.sha256(content).hexdigest() == "2a212dad9179072c6232669de3645208c7df7f7d96094dd443eb2e09324017a9"
    monkeypatch.setattr(json_utils, "call_llm", lambda *args, **kwargs: content.decode("utf-8"))
    with pytest.raises(json_utils.LLMJsonError):
        json_utils.call_llm_json("structure", "system", "prompt", max_retry=0)
