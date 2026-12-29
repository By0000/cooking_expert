from __future__ import annotations

from dataclasses import dataclass
from importlib.resources import files
import json
from typing import Any
import unicodedata

import jsonschema

from cooking.infra.canonical import content_hash
from cooking.process.validator import validate_standard_process

LABELS = frozenset({"Recipe", "Hyperedge", "Ingredient", "Tool", "Action", "State", "StandardFunction"})
RELATIONS = frozenset({"HAS_STEP", "HAS_INGREDIENT", "PERFORMS", "USES_TOOL", "INPUT", "OUTPUT",
                       "DEFINED_BY", "DEPENDS_ON", "HAS_STANDARD_FUNCTION", "IMPLEMENTS"})


def entity_key(label: str, name: str) -> str:
    return content_hash({"label": label, "name": unicodedata.normalize("NFKC", name).strip()})


@dataclass(frozen=True)
class GraphProjection:
    recipe_id: str
    nodes: list[dict[str, Any]]
    relationships: list[dict[str, Any]]
    source_assets: dict[str, Any]
    schema_version: str = "1"

    def to_dict(self) -> dict[str, Any]:
        return {"recipe_id": self.recipe_id, "schema_version": self.schema_version,
                "source_assets": self.source_assets, "nodes": self.nodes, "relationships": self.relationships}


class GraphProjector:
    version = "v2.6.0"

    def project(self, canonical: dict[str, Any], process: dict[str, Any] | None = None,
                *, source_assets: dict[str, Any] | None = None) -> GraphProjection:
        schema = json.loads(files("cooking.cdm").joinpath("schemas/canonical_recipe.schema.json").read_text(encoding="utf-8"))
        jsonschema.validate(canonical, schema)
        _validate_dependencies(canonical)
        recipe_id = canonical["recipe_id"]
        step_index = {f"{i['abstract_id']}/{i['step_id']}": i for i in canonical["step_index"]}
        steps_by_ref = {f"{group}/{s['step_id']}": s for group, steps in canonical["steps"].items() for s in steps}
        if set(step_index) != set(steps_by_ref) or len(step_index) != len(canonical["step_index"]):
            raise ValueError("Canonical step_index must cover every step exactly once")
        groups = {f"{recipe_id}_ph{phase}_ab{index}" for phase, abstracts in canonical["abstracts"].items()
                  for index, _ in enumerate(abstracts)}
        if groups != set(canonical["steps"]):
            raise ValueError("Canonical abstracts do not match step groups")
        if [i["seq"] for i in canonical["step_index"]] != list(range(len(step_index))):
            raise ValueError("Canonical step order is invalid")
        for ref, index in step_index.items():
            if not ref.startswith(f"{recipe_id}_ph{index['phase_ord']}_ab"):
                raise ValueError("Canonical step phase does not match its abstract")
        nodes: dict[tuple[str, str], dict[str, Any]] = {}
        relationships: dict[str, dict[str, Any]] = {}

        def node(label: str, key: str, **props: Any) -> str:
            nodes[(label, key)] = {"label": label, "key": key, "properties": props}
            return key

        def link(kind: str, start: tuple[str, str], end: tuple[str, str], **props: Any) -> None:
            rel = {"type": kind, "from": list(start), "to": list(end), "properties": {"recipe_id": recipe_id, **props}}
            relationships[content_hash(rel)] = rel

        node("Recipe", recipe_id, recipe_id=recipe_id, owner_recipe_id=recipe_id, name=canonical["name"],
             canonical_hash=content_hash(canonical), projector_version=self.version)
        for index, item in enumerate(canonical["ingredients"]):
            key = node("Ingredient", entity_key("Ingredient", item["name"]), name=item["name"])
            link("HAS_INGREDIENT", ("Recipe", recipe_id), ("Ingredient", key), role="ingredient", occurrence=index,
                 amount=item["amount"], unit=item["unit"], category=item["category"])
        for ref, step in steps_by_ref.items():
            group = ref.rsplit("/", 1)[0]
            if not group.startswith(recipe_id + "_ph"):
                raise ValueError("step group belongs to another recipe")
            index = step_index[ref]
            node("Hyperedge", ref, owner_recipe_id=recipe_id, recipe_id=recipe_id, abstract_id=group,
                 step_id=step["step_id"], seq=index["seq"], phase_ord=index["phase_ord"], times=step["times"])
            link("HAS_STEP", ("Recipe", recipe_id), ("Hyperedge", ref))
            for action in step["actions"]:
                key = node("Action", entity_key("Action", action), name=action)
                link("PERFORMS", ("Hyperedge", ref), ("Action", key), role="action")
            for role, field in (("INPUT", "input_state"), ("OUTPUT", "output_state")):
                state = step[field]
                # Definitions are shared; concrete state occurrences remain scoped to step/role.
                definition = content_hash({"name": state["name"], "category": state["category"]})
                node("State", definition, name=state["name"], category=state["category"], scope="definition")
                instance = node("State", f"{ref}:{role}", owner_recipe_id=recipe_id, recipe_id=recipe_id,
                                scope="instance", **state)
                link(role, ("Hyperedge", ref), ("State", instance), role=role.lower())
                link("DEFINED_BY", ("State", instance), ("State", definition))
            for dep in step["depends_on"]:
                link("DEPENDS_ON", ("Hyperedge", ref), ("Hyperedge", f"{group}/{dep}"))

        if process is not None:
            validate_standard_process(process)
            if process["dish_id"] != recipe_id:
                raise ValueError("Standard Process and Canonical IDs differ")
            covered: set[str] = set()

            def walk(function: dict[str, Any]) -> None:
                definition = {"level": function["level"], "kind": function["kind"]}
                if function["kind"] == "leaf":
                    definition["actions"] = function["params"].get("actions", [])
                elif function["kind"] in {"stage", "abstract"}:
                    definition["role"] = function["name"]
                key = node("StandardFunction", content_hash(definition), level=function["level"],
                           function_kind=function["kind"], definition_json=json.dumps(definition, ensure_ascii=False))
                link("HAS_STANDARD_FUNCTION", ("Recipe", recipe_id), ("StandardFunction", key),
                     function_id=function["function_id"], source_ref=function["source_ref"]["key"])
                if function["kind"] == "leaf":
                    ref = function["source_ref"]["key"]
                    if ref not in steps_by_ref or ref in covered:
                        raise ValueError("Standard Process leaf has no unique Canonical step")
                    if function["params"].get("depends_on") != steps_by_ref[ref]["depends_on"]:
                        raise ValueError("Standard Process and Canonical dependencies differ")
                    step = steps_by_ref[ref]
                    if any(function["params"].get(field) != step[field] for field in ("actions", "times")):
                        raise ValueError("Standard Process parameters are stale relative to Canonical")
                    if function["inputs"] != step["input_state"] or function["outputs"] != step["output_state"]:
                        raise ValueError("Standard Process states are stale relative to Canonical")
                    covered.add(ref)
                    params = {k: v for k, v in function["params"].items() if k != "name"}
                    link("IMPLEMENTS", ("Hyperedge", ref), ("StandardFunction", key),
                         function_id=function["function_id"], params_json=json.dumps(params, ensure_ascii=False))
                    # Project explicit tool declarations only; Canonical V1 has no tool field.
                    tools = function["params"].get("tools", [])
                    if not isinstance(tools, list) or any(not isinstance(tool, str) for tool in tools):
                        raise ValueError("tools must be a list of names")
                    for tool in tools:
                        tool_key = node("Tool", entity_key("Tool", tool), name=tool)
                        link("USES_TOOL", ("Hyperedge", ref), ("Tool", tool_key), role="tool")
                for child in function["children"]:
                    walk(child)

            walk(process["root_function"])
            if covered != set(steps_by_ref):
                raise ValueError("Standard Process omits Canonical steps")
        projection = GraphProjection(recipe_id, sorted(nodes.values(), key=lambda n: (n["label"], n["key"])),
                                     sorted(relationships.values(), key=content_hash), source_assets or {})
        validate_projection(projection.to_dict())
        return projection


def _validate_dependencies(canonical: dict[str, Any]) -> None:
    edges = set()
    for group, steps in canonical["steps"].items():
        deps = {s["step_id"]: s["depends_on"] for s in steps}
        if len(deps) != len(steps):
            raise ValueError("duplicate step ID")
        visited: set[str] = set()
        active: set[str] = set()

        def visit(key: str) -> None:
            if key in active:
                raise ValueError("dependency self-loop or cycle")
            if key not in deps:
                raise ValueError("dependency crosses abstract boundary or is absent")
            if key in visited:
                return
            active.add(key)
            for dep in deps[key]:
                edges.add((f"{group}/{key}", f"{group}/{dep}"))
                visit(dep)
            active.remove(key)
            visited.add(key)

        for key in deps:
            visit(key)
    if edges != {(e["from"], e["to"]) for e in canonical["edges"]}:
        raise ValueError("Canonical edges disagree with steps")


def validate_projection(document: dict[str, Any]) -> None:
    recipe_id = document["recipe_id"]
    identities = {(n["label"], n["key"]) for n in document["nodes"]}
    if len(identities) != len(document["nodes"]) or ("Recipe", recipe_id) not in identities:
        raise ValueError("invalid graph node identities")
    for node in document["nodes"]:
        if node["label"] not in LABELS:
            raise ValueError("unsupported graph label")
        if {"key", "kind"} & node["properties"].keys():
            raise ValueError("graph properties cannot overwrite entity identity")
        owner = node["properties"].get("owner_recipe_id")
        if owner is not None and owner != recipe_id:
            raise ValueError("graph node has a foreign owner")
        owned = node["label"] in {"Recipe", "Hyperedge"} or node["properties"].get("scope") == "instance"
        if owned and owner != recipe_id:
            raise ValueError("instance must declare recipe ownership")
        if not owned and owner is not None:
            raise ValueError("shared definitions must not have recipe ownership")
    for rel in document["relationships"]:
        if rel["type"] not in RELATIONS or tuple(rel["from"]) not in identities or tuple(rel["to"]) not in identities:
            raise ValueError("invalid graph relation")
        if rel["from"] == rel["to"] or rel["properties"].get("recipe_id") != recipe_id:
            raise ValueError("self-loop or foreign relation")
