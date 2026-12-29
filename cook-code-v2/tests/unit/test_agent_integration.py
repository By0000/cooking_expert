"""Offline integration: real services and storage, scripted model transport only."""
import copy
import json
from pathlib import Path

import pytest

from cooking.agent.service import AgentService
from cooking.cdm.types import Provenance
from cooking.compiler.canonicalize import to_canonical
from cooking.compiler.pipeline import CompileResult
from cooking.infra.asset_store import AssetStore
from cooking.infra.registry import SQLiteAssetRepository
from cooking.llm.gateway import LLMGateway


@pytest.fixture
def system(tmp_path):
    def store_factory():
        return AssetStore(SQLiteAssetRepository(tmp_path / "registry.sqlite3", tmp_path / "assets"))

    from legacy_graph_helpers import strict_fixture
    source = strict_fixture(json.loads(next(Path("tests/golden/baseline/compiler").glob("dish_*_graph.json")).read_text(encoding="utf-8")))
    canonical = to_canonical(source, Provenance("test", [], "sha256:" + "0" * 64))
    store = store_factory()
    try:
        store.save_compile_result(CompileResult("ok", "complete", canonical=canonical))
    finally:
        store.repository.close()
    return store_factory, canonical.recipe_id


def test_multistep_agent_receives_real_results_and_reuses_assets(system, monkeypatch):
    factory, recipe_id = system

    class ScriptedProvider:
        def __init__(self):
            self.turns = []

        def complete_tools(self, *, model, messages, tools):
            self.turns.append(copy.deepcopy(messages))
            plan = [("list_recipes", {}), ("get_process", {"recipe_id": recipe_id}),
                    ("list_devices", {}), ("build_execution", {"recipe_id": recipe_id, "device_id": "btbu_robot"})]
            index = len(self.turns) - 1
            if index == len(plan):
                return {"role": "assistant", "content": "已取得真实结果"}
            name, args = plan[index]
            return {"role": "assistant", "content": None, "tool_calls": [{"id": f"t{index}", "type": "function",
                    "function": {"name": name, "arguments": json.dumps(args)}}]}

    provider = ScriptedProvider()
    gateway = LLMGateway({"fixture": provider}, config={"routing": {"agent": "fixture"}, "providers": {"fixture": {"model": "test"}}},
                         secrets={"llm": {"providers": {"fixture": {"api_key": "test-only"}}}})
    agent = AgentService(factory, gateway)
    monkeypatch.setattr(agent, "health", lambda: {"mode": "llm"})
    result = agent.chat("查询已有菜谱，取得标准工艺和设备能力，再生成 BTBU 工艺")
    assert [t["tool"] for t in result["trace"]] == ["list_recipes", "get_process", "list_devices", "build_execution"]
    assert result["trace"][1]["result"]["status"] == "HIT"
    assert json.loads(provider.turns[1][-1]["content"])["recipes"][0]["recipe_id"] == recipe_id
    execution = agent._execute({"tool": "build_execution", "recipe_id": recipe_id, "device_id": "btbu_robot"})
    assert execution["status"] == "HIT"
    assert execution["dispatched"] is False
    assert execution["url"].startswith("/api/assets/")
    store = factory()
    try:
        assert store.read_asset("artifact", execution["asset_id"])["payload"]["device_id"] == "btbu_robot"
        assert store.asset_versions(recipe_id)
    finally:
        store.repository.close()


def test_stale_process_rebuilds_from_validated_canonical(system):
    factory, recipe_id = system
    store = factory()
    try:
        store.process_version = "v2.9-test"
        assert store.check(recipe_id).status == "STALE"
        assert store.ensure_process(recipe_id)["status"] == "MISS"
        assert store.check(recipe_id).status == "HIT"
        assert store.ensure_process(recipe_id)["status"] == "HIT"
    finally:
        store.repository.close()


def test_agent_missing_input_and_graph_are_truthful(system):
    factory, recipe_id = system
    agent = AgentService(factory)
    assert agent._execute({"tool": "compile_recipe"})["status"] == "needs_input"
    assert agent._execute({"tool": "get_process", "recipe_id": "dish_absent"})["status"] == "missing"
    graph = agent._execute({"tool": "query_graph", "recipe_id": recipe_id})
    assert graph.get("status") == "pending", graph
    assert agent._execute({"tool": "build_execution", "recipe_id": recipe_id, "device_id": "unsupported"})["status"] == "error"
