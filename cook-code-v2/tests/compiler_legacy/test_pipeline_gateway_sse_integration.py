import json
from pathlib import Path
import sys

import httpx
import pytest

from cooking.apps.api.sse import compile_events
from cooking.compiler.pipeline import compile_recipe
from cooking.llm.gateway import LLMGateway, set_default_gateway

from test_pipeline_integration import STANDARDIZE_RESPONSE, _make_structure_handler

pytestmark = pytest.mark.evidence_compiler_integration


RAW = {
    "name": "青椒炒肉丝",
    "recipeIngredient": ["150g青椒", "500g猪肉"],
    "recipeInstructions": ["青椒切丝。", "猪肉切丝腌制。", "热锅翻炒肉丝。", "加入青椒丝一起炒熟。", "装盘点缀。"],
}


class FakeProvider:
    def __init__(self, handler):
        self.handler = handler
        self.calls = []

    def complete(self, *, model, messages, max_tokens=None):
        self.calls.append((model, messages, max_tokens))
        return self.handler(messages[-1]["content"])


def _gateway(monkeypatch, *, invalid_phases=False, bad_standardize=False):
    structure_handler = _make_structure_handler({"0": 2, "1": 2, "2": 2, "3": 2, "4": 2} if invalid_phases else None)
    providers = {
        "standardize": FakeProvider(lambda _: json.dumps({"name": "坏菜谱", "ingredients": [], "steps": []}) if bad_standardize else STANDARDIZE_RESPONSE),
        "classify": FakeProvider(lambda _: json.dumps({"step": "x", "task_category": ["other"], "need_processing": False})),
        "structure": FakeProvider(structure_handler),
    }
    config = {
        "providers": {name: {"model": f"fixture-{name}"} for name in providers},
        "routing": {name: name for name in providers},
    }
    secrets = {"llm": {"providers": {name: {"api_key": "test-only"} for name in providers}}}
    gateway = LLMGateway(providers, config=config, secrets=secrets)
    monkeypatch.setattr("cooking.llm.gateway._default_gateway", None)
    set_default_gateway(gateway)
    monkeypatch.setattr(httpx, "post", lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("network call forbidden")))
    monkeypatch.setattr("cooking.compiler.pipeline.load_toml", lambda name: {"limits": {"max_llm_retry": 2}})
    return gateway, providers


def _decode(chunks):
    return [(chunk.splitlines()[0].removeprefix("event: "), json.loads(chunk.split("data: ", 1)[1])) for chunk in chunks]


def test_compile_recipe_uses_gateway_routing_and_returns_canonical(monkeypatch):
    gateway, providers = _gateway(monkeypatch)
    result = compile_recipe(raw_content=RAW, input_type="structured_json")
    assert result.status == "ok", result.diagnostics
    assert result.canonical.recipe_id == "dish_青椒炒肉丝"
    assert {name for name, provider in providers.items() if provider.calls} == {"standardize", "classify", "structure"}
    assert len(gateway._providers) == 3


def test_compile_executes_from_non_project_working_directory(monkeypatch):
    _gateway(monkeypatch)
    monkeypatch.chdir(Path(sys.prefix))
    result = compile_recipe(raw_content=RAW, input_type="structured_json")
    assert result.status == "ok", result.diagnostics
    assert result.canonical.recipe_id == "dish_青椒炒肉丝"


def test_real_pipeline_progress_is_wrapped_as_v2_sse(monkeypatch):
    _gateway(monkeypatch)
    events = _decode(list(compile_events(
        lambda **kwargs: compile_recipe(raw_content=RAW, input_type="structured_json", **kwargs),
        job_id="job-1", recipe_id="recipe-1",
    )))
    assert [kind for kind, _ in events] == ["start", *(["progress"] * 5), "complete"]
    assert events[0][1]["contract"] == "v2-core-sse/1"
    progress = [payload for kind, payload in events if kind == "progress"]
    assert [payload["stage"] for payload in progress] == ["adapt", "standardize", "refine", "structure", "validate"]
    assert all(payload["contract"] == "v2-core-sse/1" for payload in progress)
    assert events[-1][1]["final_json"]["dish"]["dish_id"] == "dish_青椒炒肉丝"


def test_real_pipeline_pending_review_has_distinct_sse_terminal_event(monkeypatch):
    _gateway(monkeypatch, invalid_phases=True)
    events = _decode(list(compile_events(
        lambda **kwargs: compile_recipe(raw_content=RAW, input_type="structured_json", **kwargs),
        job_id="job-2", recipe_id="recipe-2",
    )))
    assert events[-1][0] == "review_required"
    assert events[-1][1]["status"] == "pending_review"
    assert events[-1][1]["review"]["status"] == "pending_review"


def test_real_pipeline_failure_uses_error_sse_event(monkeypatch):
    _gateway(monkeypatch, bad_standardize=True)
    events = _decode(list(compile_events(
        lambda **kwargs: compile_recipe(raw_content=RAW, input_type="structured_json", **kwargs),
        job_id="job-3", recipe_id="recipe-3",
    )))
    assert events[-1][0] == "error"
    assert events[-1][1]["stage"] == "standardize"
    assert events[-1][1]["contract"] == "v2-core-sse/1"
