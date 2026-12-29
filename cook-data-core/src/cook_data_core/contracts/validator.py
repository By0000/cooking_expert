from __future__ import annotations

import jsonschema


from .ids import expected_leaf_source_key, parse_leaf_source_key
from .schema import STANDARD_PROCESS_SCHEMA, validate_v1_2_keys


class StandardProcessError(ValueError):
    """Raised when a Standard Process document violates V1.2 invariants."""


def validate_standard_process(document: dict, canonical=None) -> None:
    try:
        validate_v1_2_keys(document)
        jsonschema.validate(document, STANDARD_PROCESS_SCHEMA)
    except (ValueError, jsonschema.ValidationError) as exc:
        raise StandardProcessError(f"Standard Process V1.2 schema validation failed: {exc}") from exc

    if document["schema_version"] != "V1.2":
        raise StandardProcessError("schema_version must remain V1.2")

    seen_ids: set[str] = set()
    seen_leaf_keys: set[str] = set()
    leaves_by_key: dict[str, dict] = {}

    def visit(node: dict, parent_id: str | None = None, expected_level: str | None = None) -> None:
        function_id = node["function_id"]
        if function_id in seen_ids:
            raise StandardProcessError(f"duplicate function_id: {function_id}")
        seen_ids.add(function_id)
        if expected_level is not None and (node["level"] != expected_level or node["kind"] != {
            "L2": "stage", "L3": "abstract", "L4": "leaf"
        }[expected_level]):
            raise StandardProcessError(f"invalid tree level/kind at {function_id}")
        if parent_id is not None and not function_id.startswith(parent_id + "_"):
            raise StandardProcessError(f"function_id is outside parent namespace: {function_id}")

        source_ref = node["source_ref"]
        if source_ref["layer"] != node["level"]:
            raise StandardProcessError(f"source_ref layer differs from node level: {function_id}")
        if node["level"] == "L4":
            parsed = parse_leaf_source_key(source_ref["key"])
            if parsed is None:
                raise StandardProcessError(f"invalid leaf source_ref: {source_ref['key']}")
            group_key, step_id = parsed
            expected_id = f"F_{group_key.rsplit('_ph', 1)[0]}_P{group_key.split('_ph', 1)[1].split('_ab', 1)[0]}_A{group_key.rsplit('_ab', 1)[1]}_S{step_id}"
            if function_id != expected_id:
                raise StandardProcessError(f"leaf ID does not match source_ref: {function_id}")
            seen_leaf_keys.add(source_ref["key"])
            leaves_by_key[source_ref["key"]] = node
        for child in node["children"]:
            level = {"L0": "L2", "L2": "L3", "L3": "L4"}.get(node["level"])
            if level is None:
                raise StandardProcessError(f"leaf cannot have children: {function_id}")
            visit(child, function_id, level)

    root = document["root_function"]
    if root["level"] != "L0" or root["kind"] != "root" or root["function_id"] != f"F_{document['dish_id']}":
        raise StandardProcessError("root identity is inconsistent with dish_id")
    visit(root)

