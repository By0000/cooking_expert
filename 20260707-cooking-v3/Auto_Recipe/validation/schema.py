"""
JSON Schema 定义，对齐 v3 项目 agent_core.py 里 write_tags/write_phases/
write_abstracts/write_steps 的 input_schema。用 jsonschema 库做结构校验
（阶段5第一层：字段/类型是否合规，不涉及语义）。
"""

TAGS_SCHEMA = {
    "type": "array",
    "items": {
        "type": "object",
        "properties": {"dimension": {"type": "string"}, "value": {"type": "string"}},
        "required": ["dimension", "value"],
    },
}

PHASES_SCHEMA = {
    "type": "array",
    "items": {
        "type": "object",
        "properties": {
            "name": {"type": "string"}, "ord": {"type": "integer"}, "description": {"type": "string"},
        },
        "required": ["name", "ord"],
    },
}

ABSTRACTS_SCHEMA = {
    "type": "array",
    "items": {
        "type": "object",
        "properties": {"name": {"type": "string"}},
        "required": ["name"],
    },
}

STEP_ITEM_SCHEMA = {
    "type": "object",
    "properties": {
        "step_id": {"type": "string"},
        "name": {"type": "string"},
        "actions": {"type": "array", "items": {"type": "string"}},
        "times": {"type": "array", "items": {"type": "string"}},
        "depends_on": {"type": "array", "items": {"type": "string"}},
        "input_state": {"type": "object"},
        "output_state": {"type": "object"},
    },
    "required": ["step_id", "name"],
}

STEPS_SCHEMA = {"type": "array", "items": STEP_ITEM_SCHEMA}
