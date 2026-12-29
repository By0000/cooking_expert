"""Test-only bridge for executing the read-only legacy structure compiler.

The bridge imports only legacy structure modules, patches every LLM boundary,
and never invokes legacy storage/configuration code.  It is intentionally kept
under tests/replay and writes no files.
"""
from __future__ import annotations

import importlib
import json
import socket
import sys
from pathlib import Path
from typing import Any

from .ordered_replay import OrderedReplayTable


OLD_ROOT = Path(r"D:\work\cooking-code\20260707-cooking-v3\Auto_Recipe")


def run_legacy_structure(recipe: dict[str, Any], table: OrderedReplayTable) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Run legacy ``structure_recipe`` with a fixed, finite response stream."""
    if not OLD_ROOT.is_dir():
        raise RuntimeError(f"legacy compiler root is unavailable: {OLD_ROOT}")
    old_path = str(OLD_ROOT)
    sys.path.insert(0, old_path)
    original_connect = socket.socket.connect
    def blocked_connect(*args, **kwargs):
        raise AssertionError("network access is forbidden during legacy replay")
    socket.socket.connect = blocked_connect
    try:
        tags = importlib.import_module("structure.tags")
        phases = importlib.import_module("structure.phases")
        abstracts = importlib.import_module("structure.abstracts")
        steps = importlib.import_module("structure.steps")
        structurer = importlib.import_module("structure.structurer")

        def fixed_response(task: str, system: str, prompt: str, max_retry: int = 2) -> str:
            return json.loads(table.take(task, prompt))

        for module in (tags, phases, abstracts, steps):
            module.call_llm_json = fixed_response
        original_assign = structurer.assign_phases
        def traced_assign(steps_value, *args, **kwargs):
            result = original_assign(steps_value, *args, **kwargs)
            if table.calls:
                table.calls[-1]["return_preview"] = repr(result)[:240]
            return result
        structurer.assign_phases = traced_assign
        result = structurer.structure_recipe(recipe)
        return result, list(table.calls)
    finally:
        socket.socket.connect = original_connect
        sys.path.remove(old_path)
        for name in list(sys.modules):
            if name == "structure" or name.startswith("structure.") or name in {"config", "llm", "utils"} or name.startswith(("config.", "llm.", "utils.")):
                del sys.modules[name]
