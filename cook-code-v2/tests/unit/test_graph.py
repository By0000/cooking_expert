from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path

import pytest

from cooking.cdm.types import Provenance
from cooking.compiler.canonicalize import to_canonical
from cooking.compiler.pipeline import CompileResult
from cooking.graph.neo4j import DELETE_INSTANCES, DELETE_RELATIONS, LOCK_RECIPE, Neo4jGraphStore
from cooking.graph.projector import GraphProjector
from cooking.graph.service import find_recipes, project_recipe, query_recipe
from cooking.infra.asset_store import AssetStore
from cooking.infra.canonical import content_hash
from cooking.infra.registry import SQLiteAssetRepository

SOURCE = Path(__file__).resolve().parents[1] / "golden/baseline/standard_process/dish_冬笋炒肉丝/source_graph.json"


def seed(store, *, other=False, changed=False):
    from legacy_graph_helpers import strict_fixture
    source = strict_fixture(json.loads(SOURCE.read_text(encoding="utf-8")))
    if other:
        source = json.loads(json.dumps(source, ensure_ascii=False).replace(source["dish"]["dish_id"], "dish_graph_other"))
    if changed:
        next(iter(source["steps"].values()))[0]["times"] = ["900s"]
    canonical = to_canonical(source, Provenance("fixture-import", [], content_hash(source)))
    store.save_compile_result(CompileResult("ok", "complete", canonical=canonical))
    return canonical.recipe_id


class RecordingDriver:
    """Model the small transaction protocol offline; this is not a Cypher engine."""
    def __init__(self):
        self.nodes = {}
        self.rels = {}
        self.queries = []
        self.fail = False

    def session(self, **kwargs):
        return self

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def execute_write(self, callback, *args):
        before = deepcopy((self.nodes, self.rels))
        try:
            return callback(self, *args)
        except Exception:
            self.nodes, self.rels = before
            raise

    def run(self, query, **params):
        self.queries.append((query, params))
        recipe_id = params.get("id")
        if query == LOCK_RECIPE:
            self.nodes[("Recipe", recipe_id)] = {"owner_recipe_id": recipe_id}
        elif query == DELETE_RELATIONS:
            self.rels = {k: r for k, r in self.rels.items() if r["props"]["recipe_id"] != recipe_id}
        elif query == DELETE_INSTANCES or query.startswith("MATCH (n:V26Entity {owner_recipe_id"):
            remove_root = query != DELETE_INSTANCES
            self.nodes = {k: n for k, n in self.nodes.items()
                          if n.get("owner_recipe_id") != recipe_id or (k[0] == "Recipe" and not remove_root)}
        elif query.startswith("UNWIND"):
            if self.fail:
                raise RuntimeError("offline injected transaction failure")
            if "MERGE (n:" in query:
                for row in params["rows"]:
                    self.nodes[(params["kind"], row["key"])] = row["props"]
            else:
                for row in params["rows"]:
                    assert (row["ak"], row["a"]) in self.nodes
                    assert (row["bk"], row["b"]) in self.nodes
                    self.rels[row["key"]] = row
        return self

    def consume(self):
        pass


def test_real_recipe_persists_idempotent_projection_and_queries(tmp_path):
    database = tmp_path / "registry.sqlite3"
    with SQLiteAssetRepository(database) as repository:
        store = AssetStore(repository)
        recipe_id = seed(store)
        first = project_recipe(store, recipe_id)
        second = project_recipe(store, recipe_id)
        assert first == second
        assert repository.connection.execute("SELECT count(*) FROM graph_projections").fetchone()[0] == 1
        assert find_recipes(store, "Ingredient", "冬笋") == [recipe_id]
        assert find_recipes(store, "Action", "腌制") == [recipe_id]
        assert find_recipes(store, "Tool", "unrecorded") == []
    with SQLiteAssetRepository(database) as repository:
        doc = query_recipe(AssetStore(repository), recipe_id)
        assert doc["sync_status"] == "pending" and not doc["stale"]
        assert len([n for n in doc["nodes"] if n["label"] == "Hyperedge"]) == 8
        assert len([r for r in doc["relationships"] if r["type"] == "IMPLEMENTS"]) == 8
        assert len(doc["source_assets"]) == 2


def test_atomic_recipe_replacement_and_deletion_preserve_shared_nodes_offline(tmp_path):
    driver = RecordingDriver()
    sink = Neo4jGraphStore("unused", "unused", "unused", driver=driver)
    with SQLiteAssetRepository(tmp_path / "registry.sqlite3") as repository:
        store = AssetStore(repository)
        first_id, other_id = seed(store), seed(store, other=True)
        first = project_recipe(store, first_id, sink=sink)
        assert first["status"] == "imported"
        project_recipe(store, other_id, sink=sink)
        counts = (len(driver.nodes), len(driver.rels))
        project_recipe(store, first_id, sink=sink)
        assert counts == (len(driver.nodes), len(driver.rels))
        other_nodes = {k: deepcopy(v) for k, v in driver.nodes.items() if v.get("owner_recipe_id") == other_id}
        seed(store, changed=True)
        project_recipe(store, first_id, sink=sink)
        assert all(driver.nodes[k] == v for k, v in other_nodes.items())
        project_recipe(store, first_id, sink=sink, delete=True)
        assert all(n.get("owner_recipe_id") != first_id for n in driver.nodes.values())
        assert all(driver.nodes[k] == v for k, v in other_nodes.items())
        assert any(k[0] == "Ingredient" for k in driver.nodes)
        assert query_recipe(store, first_id)["operation"] == "delete"
        assert first_id not in find_recipes(store, "Ingredient", "冬笋")
        assert other_id in find_recipes(store, "Ingredient", "冬笋")
        assert store.get_layers(first_id)["canonical"] is not None
        project_recipe(store, first_id, sink=sink)
        assert query_recipe(store, first_id)["operation"] == "upsert"


def test_graph_failure_keeps_assets_and_durable_retry_status(tmp_path):
    driver = RecordingDriver()
    sink = Neo4jGraphStore("unused", "unused", "unused", driver=driver)
    with SQLiteAssetRepository(tmp_path / "registry.sqlite3") as repository:
        store = AssetStore(repository)
        recipe_id = seed(store)
        project_recipe(store, recipe_id, sink=sink)
        before_graph = deepcopy((driver.nodes, driver.rels))
        before_assets = store.get_layers(recipe_id)
        driver.fail = True
        result = project_recipe(store, recipe_id, sink=sink)
        assert result["status"] == "failed"
        assert (driver.nodes, driver.rels) == before_graph
        assert query_recipe(store, recipe_id)["sync_status"] == "failed"
        assert store.get_layers(recipe_id) == before_assets
        driver.fail = False
        assert project_recipe(store, recipe_id, sink=sink)["status"] == "imported"


@pytest.mark.parametrize("mode", ["self_loop", "cross_abstract", "cycle"])
def test_projector_rejects_invalid_dependencies(tmp_path, mode):
    with SQLiteAssetRepository(tmp_path / "registry.sqlite3") as repository:
        store = AssetStore(repository)
        recipe_id = seed(store)
        layers = store.get_layers(recipe_id)
        canonical = deepcopy(layers["canonical"])
        steps = next(iter(canonical["steps"].values()))
        steps[0]["depends_on"] = [steps[0]["step_id"] if mode == "self_loop" else "other_group/s0"]
        if mode == "cycle":
            steps[0]["depends_on"] = [steps[1]["step_id"]]
            steps[1]["depends_on"] = [steps[0]["step_id"]]
        with pytest.raises(ValueError, match="dependency"):
            GraphProjector().project(canonical, layers["process"])


def test_explicit_tools_and_standard_function_lookup(tmp_path):
    with SQLiteAssetRepository(tmp_path / "registry.sqlite3") as repository:
        store = AssetStore(repository)
        recipe_id = seed(store)
        layers = store.get_layers(recipe_id)
        leaf = layers["process"]["root_function"]["children"][0]["children"][0]["children"][0]
        leaf["params"]["tools"] = ["knife"]
        projection = GraphProjector().project(layers["canonical"], layers["process"]).to_dict()
        assert any(n["label"] == "Tool" and n["properties"]["name"] == "knife" for n in projection["nodes"])
        project_recipe(store, recipe_id)
        function = next(n for n in query_recipe(store, recipe_id)["nodes"] if n["label"] == "StandardFunction")
        assert find_recipes(store, "StandardFunction", function["key"]) == [recipe_id]


def test_canonical_only_projection_and_mismatched_process_rejection(tmp_path):
    with SQLiteAssetRepository(tmp_path / "registry.sqlite3") as repository:
        store = AssetStore(repository)
        recipe_id = seed(store)
        layers = store.get_layers(recipe_id)
        canonical = layers["canonical"]
        projection = GraphProjector().project(canonical)
        assert not any(n["label"] == "StandardFunction" for n in projection.nodes)
        changed = deepcopy(canonical)
        next(iter(changed["steps"].values()))[0]["times"] = ["901s"]
        with pytest.raises(ValueError, match="stale"):
            GraphProjector().project(changed, layers["process"])
