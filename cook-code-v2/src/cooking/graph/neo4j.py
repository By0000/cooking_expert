from __future__ import annotations

import re
from typing import Any

from cooking.core.config import load_toml
from cooking.core.errors import ConfigurationError
from cooking.core.secrets import load_secrets
from cooking.infra.canonical import content_hash

from .projector import GraphProjection, LABELS, RELATIONS, validate_projection

# Every mutation is scoped to this projection namespace and one recipe.
DELETE_RELATIONS = "MATCH ()-[r:V26_REL {recipe_id:$id}]->() DELETE r"
DELETE_INSTANCES = "MATCH (n:V26Entity {owner_recipe_id:$id}) WHERE n.kind <> 'Recipe' DETACH DELETE n"
LOCK_RECIPE = "MERGE (r:V26Entity:Recipe {kind:'Recipe', key:$id}) SET r.owner_recipe_id=$id"


class Neo4jGraphStore:
    """Neo4j 5 sink with atomic recipe replacement and scoped deletion."""

    def __init__(self, uri: str, username: str, password: str, database: str = "neo4j", *, driver: Any = None) -> None:
        if driver is None:
            from neo4j import GraphDatabase

            uri = re.sub(r"://localhost(?=[:/]|$)", "://127.0.0.1", uri, flags=re.IGNORECASE)
            driver = GraphDatabase.driver(uri, auth=(username, password), connection_timeout=5,
                                          connection_acquisition_timeout=10, max_transaction_retry_time=5)
        self.driver = driver
        self.database = database

    @classmethod
    def from_config(cls) -> "Neo4jGraphStore":
        config = load_toml("graph.toml")["graph"]
        if not config.get("uri"):
            raise ConfigurationError("graph.uri is empty; configure config/graph.toml before Neo4j synchronization")
        password = load_secrets().get("graph", {}).get("password")
        if not password:
            raise ConfigurationError("graph.password is missing from new-project secrets")
        return cls(config["uri"], config["username"], password, config.get("database", "neo4j"))

    def close(self) -> None:
        self.driver.close()

    def ensure_constraints(self) -> None:
        query = "CREATE CONSTRAINT v26_entity_identity IF NOT EXISTS FOR (n:V26Entity) REQUIRE (n.kind, n.key) IS UNIQUE"
        with self.driver.session(database=self.database) as session:
            session.run(query).consume()

    def write(self, projection: GraphProjection | dict[str, Any]) -> None:
        document = projection.to_dict() if isinstance(projection, GraphProjection) else projection
        validate_projection(document)
        self.ensure_constraints()
        with self.driver.session(database=self.database) as session:
            session.execute_write(self._replace_recipe, document)

    @staticmethod
    def _replace_recipe(tx: Any, document: dict[str, Any]) -> None:
        recipe_id = document["recipe_id"]
        tx.run(LOCK_RECIPE, id=recipe_id).consume()
        tx.run(DELETE_RELATIONS, id=recipe_id).consume()
        tx.run(DELETE_INSTANCES, id=recipe_id).consume()
        for label in sorted(LABELS):
            rows = [{"key": n["key"], "props": n["properties"]} for n in document["nodes"] if n["label"] == label]
            if rows:
                query = f"UNWIND $rows AS row MERGE (n:V26Entity:{label} {{kind:$kind, key:row.key}}) SET n += row.props"
                tx.run(query, rows=rows, kind=label).consume()
        for kind in sorted(RELATIONS):
            rows = [{"ak": r["from"][0], "a": r["from"][1], "bk": r["to"][0], "b": r["to"][1],
                     "key": content_hash(r), "props": r["properties"]}
                    for r in document["relationships"] if r["type"] == kind]
            if rows:
                query = " ".join((
                    "UNWIND $rows AS row MATCH (a:V26Entity {kind:row.ak, key:row.a}),",
                    "(b:V26Entity {kind:row.bk, key:row.b})",
                    "MERGE (a)-[r:V26_REL {key:row.key}]->(b) SET r = row.props, r.type=$kind",
                ))
                tx.run(query, rows=rows, kind=kind).consume()
        query = "MATCH (r:V26Entity {kind:'Recipe', key:$id}) SET r.projection_hash=$hash, r.source_assets_json=$sources"
        import json

        tx.run(query, id=recipe_id, hash=content_hash(document), sources=json.dumps(document["source_assets"], ensure_ascii=False)).consume()

    def delete_recipe(self, recipe_id: str) -> None:
        if not recipe_id or not recipe_id.startswith("dish_"):
            raise ValueError("a specific Recipe ID is required")
        with self.driver.session(database=self.database) as session:
            session.execute_write(self._delete_recipe, recipe_id)

    @staticmethod
    def _delete_recipe(tx: Any, recipe_id: str) -> None:
        tx.run(LOCK_RECIPE, id=recipe_id).consume()
        tx.run(DELETE_RELATIONS, id=recipe_id).consume()
        tx.run("MATCH (n:V26Entity {owner_recipe_id:$id}) DETACH DELETE n", id=recipe_id).consume()

    def query_recipe(self, recipe_id: str) -> dict[str, Any]:
        query = " ".join((
            "MATCH (a:V26Entity)-[r:V26_REL {recipe_id:$id}]->(b:V26Entity)",
            "RETURN a.kind AS ak, a.key AS akey, properties(a) AS ap,",
            "b.kind AS bk, b.key AS bkey, properties(b) AS bp, r.type AS type, properties(r) AS rp",
        ))
        nodes = {}
        relationships = []
        with self.driver.session(database=self.database) as session:
            for row in session.run(query, id=recipe_id):
                for prefix in ("a", "b"):
                    key = (row[prefix + "k"], row[prefix + "key"])
                    nodes[key] = {"label": key[0], "key": key[1], "properties": dict(row[prefix + "p"])}
                relationships.append({"type": row["type"], "from": [row["ak"], row["akey"]],
                                      "to": [row["bk"], row["bkey"]], "properties": dict(row["rp"])})
        return {"recipe_id": recipe_id, "nodes": list(nodes.values()), "relationships": relationships}

    def find_recipes(self, label: str, name: str) -> list[str]:
        if label not in {"Ingredient", "Action", "Tool", "StandardFunction"}:
            raise ValueError("search label must be Ingredient, Action, Tool or StandardFunction")
        field = "key" if label == "StandardFunction" else "name"
        query = " ".join((
            "MATCH ()-[r:V26_REL]->(n:V26Entity)",
            f"WHERE n.kind=$kind AND n.{field}=$value",
            "RETURN DISTINCT r.recipe_id AS recipe_id ORDER BY recipe_id",
        ))
        with self.driver.session(database=self.database) as session:
            return [r["recipe_id"] for r in session.run(query, kind=label, value=name)]
