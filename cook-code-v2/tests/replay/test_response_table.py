import pytest

import cooking.compiler.json_utils as json_utils
from cooking.compiler.json_utils import LLMJsonError
from replay.response_table import ReplayMismatch, ReplayResponseTable, ResponseProvenance, input_features


def _provenance() -> ResponseProvenance:
    return ResponseProvenance(
        kind="derived_from_recorded_stage_artifact",
        source_file="old/02_standardized.json",
        source_sha256="sha256:" + "a" * 64,
        conversion_rule="copy name, ingredients, and steps fields",
    )


def test_feature_hash_excludes_algorithm_outputs():
    value = {"steps": [{"name": "炒菜", "step_id": "s0", "depends_on": ["s0"], "input": "肉"}], "diagnostics": ["x"]}
    assert input_features(value) == {"steps": [{"input": "肉", "name": "炒菜"}]}


def test_replay_table_matches_and_consumes_exactly_once():
    table = ReplayResponseTable()
    table.add(task="structure", features={"steps": ["切菜"]}, payload="{}", provenance=_provenance())
    assert table.take("structure", {"steps": ["切菜"]}) == "{}"
    with pytest.raises(ReplayMismatch, match="exhausted"):
        table.take("structure", {"steps": ["切菜"]})


def test_replay_table_fails_closed_on_unexpected_feature_and_unused_response():
    table = ReplayResponseTable()
    table.add(task="structure", features={"steps": ["切菜"]}, payload="{}", provenance=_provenance())
    with pytest.raises(ReplayMismatch, match="unexpected"):
        table.take("structure", {"steps": ["炒菜"]})
    with pytest.raises(ReplayMismatch, match="not consumed"):
        table.assert_consumed()


def test_historical_llm_response_requires_explicit_approved_recording():
    table = ReplayResponseTable()
    with pytest.raises(ValueError, match="approved recorded"):
        table.add(
            task="structure",
            features={"steps": ["切菜"]},
            payload="{}",
            provenance=ResponseProvenance("historical_llm_response", "missing", "sha256:" + "b" * 64, "none"),
        )


def test_malformed_response_exhausts_retries_with_explainable_error(monkeypatch):
    malformed = '{"incomplete": true'
    monkeypatch.setattr(json_utils, "call_llm", lambda *args, **kwargs: malformed)
    with pytest.raises(LLMJsonError) as caught:
        json_utils.call_llm_json("structure", "system", "prompt", max_retry=1)
    assert caught.value.task == "structure"
    assert caught.value.last_raw_response == malformed
