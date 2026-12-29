"""Frozen V1.2 Standard Process payload and recursive function-node schema."""

from __future__ import annotations

V1_2_KEYS = frozenset({
    "schema_version",
    "dish_id",
    "recipe_name",
    "source_graph_ref",
    "tags",
    "ingredients",
    "root_function",
})

FUNCTION_NODE_SCHEMA = {
    "type": "object",
    "required": [
        "function_id", "name", "level", "kind", "source_ref", "params",
        "inputs", "outputs", "constraints", "children",
    ],
    "properties": {
        "function_id": {"type": "string", "minLength": 1},
        "name": {"type": "string"},
        "level": {"enum": ["L0", "L2", "L3", "L4"]},
        "kind": {"enum": ["root", "stage", "abstract", "leaf"]},
        "source_ref": {
            "type": "object",
            "required": ["layer", "key"],
            "properties": {
                "layer": {"enum": ["L0", "L2", "L3", "L4"]},
                "key": {"type": "string", "minLength": 1},
            },
            "additionalProperties": False,
        },
        "params": {"type": "object"},
        "inputs": {"type": "object"},
        "outputs": {"type": "object"},
        "constraints": {"type": "object"},
        "children": {"type": "array", "items": {"$ref": "#/$defs/function"}},
        "metadata": {"type": "object"},
    },
    "additionalProperties": True,
}

STANDARD_PROCESS_SCHEMA = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "type": "object",
    "required": sorted(V1_2_KEYS),
    "properties": {
        "schema_version": {"const": "V1.2"},
        "dish_id": {"type": "string", "minLength": 1},
        "recipe_name": {"type": "string"},
        "source_graph_ref": {"type": "string", "minLength": 1},
        "tags": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["dimension", "value"],
                "properties": {"dimension": {"type": "string"}, "value": {"type": "string"}},
                "additionalProperties": False,
            },
        },
        "ingredients": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["name", "amount", "unit", "category"],
                "properties": {
                    "name": {"type": "string"},
                    "amount": {"type": ["number", "null"]},
                    "unit": {"type": "string"},
                    "category": {"enum": ["ingredient", "seasoning"]},
                },
                "additionalProperties": False,
            },
        },
        "root_function": {"$ref": "#/$defs/function"},
    },
    "additionalProperties": True,
    "$defs": {"function": FUNCTION_NODE_SCHEMA},
}


def validate_v1_2_keys(payload: dict) -> None:
    actual = frozenset(payload)
    if actual != V1_2_KEYS:
        extra = sorted(actual - V1_2_KEYS)
        missing = sorted(V1_2_KEYS - actual)
        raise ValueError(f"Standard Process V1.2 key mismatch; extra={extra}, missing={missing}")
