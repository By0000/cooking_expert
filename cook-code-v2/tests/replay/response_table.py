from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
from typing import Any, Callable


class ReplayMismatch(AssertionError):
    """Raised when a replay asks for an unrecorded or exhausted response."""


@dataclass(frozen=True)
class ResponseProvenance:
    kind: str
    source_file: str
    source_sha256: str
    conversion_rule: str
    related_source_file: str = ""
    related_source_sha256: str = ""
    field_paths: tuple[str, ...] = ()


@dataclass
class _Response:
    task: str
    feature_hash: str
    payload: str
    provenance: ResponseProvenance
    uses: int = 0
    max_uses: int = 1


def input_features(value: Any) -> Any:
    """Remove outputs that must be produced by deterministic V2 code.

    Replay matching must not use dependency edges, generated step IDs, validation
    diagnostics, or equivalent derived fields as LLM input features.
    """
    forbidden = {"depends_on", "step_id", "diagnostics", "issues", "edges", "_structure_issues"}
    if isinstance(value, dict):
        return {key: input_features(item) for key, item in sorted(value.items()) if key not in forbidden}
    if isinstance(value, list):
        return [input_features(item) for item in value]
    return value


def feature_hash(value: Any) -> str:
    encoded = json.dumps(input_features(value), ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return "sha256:" + hashlib.sha256(encoded).hexdigest()


class ReplayResponseTable:
    """Finite response table with fail-closed task/feature matching."""

    def __init__(self) -> None:
        self._responses: dict[tuple[str, str], list[_Response]] = {}
        self.calls: list[dict[str, Any]] = []

    def add(
        self,
        *,
        task: str,
        features: Any,
        payload: str,
        provenance: ResponseProvenance,
        max_uses: int = 1,
    ) -> None:
        if provenance.kind == "historical_llm_response":
            raise ValueError("historical_llm_response requires an approved recorded response file")
        if max_uses < 1:
            raise ValueError("max_uses must be positive")
        key = (task, feature_hash(features))
        self._responses.setdefault(key, []).append(_Response(task, key[1], payload, provenance, max_uses=max_uses))

    def take(self, task: str, features: Any) -> str:
        key = (task, feature_hash(features))
        self.calls.append({"task": task, "feature_hash": key[1]})
        entries = self._responses.get(key)
        if not entries:
            raise ReplayMismatch(f"unexpected replay call: task={task!r}, feature_hash={key[1]}")
        for entry in entries:
            if entry.uses < entry.max_uses:
                entry.uses += 1
                return entry.payload
        raise ReplayMismatch(f"replay response exhausted: task={task!r}, feature_hash={key[1]}")

    def assert_consumed(self) -> None:
        unused = [entry for entries in self._responses.values() for entry in entries if entry.uses == 0]
        if unused:
            summary = ", ".join(f"{item.task}:{item.feature_hash}" for item in unused)
            raise ReplayMismatch(f"replay responses were not consumed: {summary}")


class TableProvider:
    """Gateway provider adapter used by V2 tests; never performs network I/O."""

    def __init__(self, task: str, table: ReplayResponseTable, features: Callable[[list[dict[str, str]]], Any] | None = None):
        self.task = task
        self.table = table
        self.features = features or (lambda messages: messages[-1]["content"])

    def complete(self, *, model: str, messages: list[dict[str, str]], max_tokens: int | None = None) -> str:
        return self.table.take(self.task, self.features(messages))
