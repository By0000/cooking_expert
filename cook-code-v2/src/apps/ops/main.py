from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from cooking.cdm.types import Provenance
from cooking.compiler.canonicalize import to_canonical
from cooking.process.preview import render_preview
from cooking.process.service import build_process, write_process_result
from cooking.process.validator import validate_standard_process


def _read_json(path: Path) -> dict:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"JSON document must be an object: {path}")
    return value


def _build(args: argparse.Namespace) -> int:
    source_bytes = args.compiler_output.read_bytes()
    source = json.loads(source_bytes)
    provenance = Provenance("ops/v2.4", [], "sha256:" + hashlib.sha256(source_bytes).hexdigest())
    canonical = to_canonical(source, provenance)
    result = build_process(canonical, source_graph_ref=args.compiler_output.name, use_llm=args.use_llm)
    process_path, metadata_path = write_process_result(result, args.output_dir)
    print(json.dumps({"process": str(process_path), "metadata": str(metadata_path)}, ensure_ascii=False))
    return 0


def _validate(args: argparse.Namespace) -> int:
    validate_standard_process(_read_json(args.document))
    print(json.dumps({"valid": True, "document": str(args.document)}, ensure_ascii=False))
    return 0


def _inspect(args: argparse.Namespace) -> int:
    document = _read_json(args.document)
    validate_standard_process(document)
    print(render_preview(document))
    return 0


def _graph(args: argparse.Namespace) -> int:
    from cooking.graph.neo4j import Neo4jGraphStore
    from cooking.graph.service import find_recipes, project_recipe, query_recipe
    from cooking.infra.asset_store import AssetStore
    from cooking.infra.registry import SQLiteAssetRepository

    if args.graph_command == "delete" and args.confirm_recipe_id != args.recipe_id:
        raise ValueError("delete requires --confirm-recipe-id matching the specific Recipe ID")
    with SQLiteAssetRepository(args.registry, args.blobs) as repository:
        store = AssetStore(repository)
        if args.graph_command in {"project", "delete"}:
            result = project_recipe(store, args.recipe_id, delete=args.graph_command == "delete")
            if args.sync:
                try:
                    sink = Neo4jGraphStore.from_config()
                except Exception as exc:
                    result["error_type"] = type(exc).__name__
                    result["message"] = "Neo4j is not configured; durable pending projection retained"
                else:
                    try:
                        result = project_recipe(store, args.recipe_id, sink=sink, delete=args.graph_command == "delete")
                    finally:
                        sink.close()
        elif args.graph_command == "query":
            result = query_recipe(store, args.recipe_id)
        else:
            result = {"recipe_ids": find_recipes(store, args.label, args.name)}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 1 if result.get("status") == "failed" or result.get("error_type") else 0


def main() -> None:
    parser = argparse.ArgumentParser(prog="cooking-ops", description="Cooking V2 operations")
    commands = parser.add_subparsers(dest="command", required=True)
    process = commands.add_parser("process", help="build, validate, or inspect Standard Process V1.2")
    process_commands = process.add_subparsers(dest="process_command", required=True)

    build = process_commands.add_parser("build", help="build from a Compiler final JSON artifact")
    build.add_argument("compiler_output", type=Path)
    build.add_argument("output_dir", type=Path)
    build.add_argument("--use-llm", action="store_true", help="fill permitted content fields through the configured LLM Gateway")
    build.set_defaults(handler=_build)

    validate = process_commands.add_parser("validate", help="validate a Standard Process JSON document")
    validate.add_argument("document", type=Path)
    validate.set_defaults(handler=_validate)

    inspect = process_commands.add_parser("inspect", help="render a readable process-tree preview")
    inspect.add_argument("document", type=Path)
    inspect.set_defaults(handler=_inspect)

    graph = commands.add_parser("graph", help="project, query or delete one derived recipe graph")
    graph.add_argument("--registry", type=Path, default=Path("var/registry.sqlite3"))
    graph.add_argument("--blobs", type=Path, default=None)
    graph_commands = graph.add_subparsers(dest="graph_command", required=True)
    for command in ("project", "query", "delete"):
        graph_command = graph_commands.add_parser(command)
        graph_command.add_argument("recipe_id")
        if command in {"project", "delete"}:
            graph_command.add_argument("--sync", action="store_true", help="also synchronize to configured Neo4j")
        if command == "delete":
            graph_command.add_argument("--confirm-recipe-id", required=True)
        graph_command.set_defaults(handler=_graph)
    find = graph_commands.add_parser("find")
    find.add_argument("label", choices=["Ingredient", "Action", "Tool", "StandardFunction"])
    find.add_argument("name", help="entity name, or StandardFunction definition key")
    find.set_defaults(handler=_graph)

    args = parser.parse_args()
    raise SystemExit(args.handler(args))


if __name__ == "__main__":
    main()
