"""Fail-closed ordered response replay used by the GM-01b harness.

The table deliberately treats a response as a function of both the task and the
request fingerprint.  The expected fingerprints are captured once for each
isolated compiler side and then checked on every replay invocation.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .response_table import ReplayMismatch, ResponseProvenance, feature_hash


@dataclass(frozen=True)
class OrderedResponse:
    task: str
    payload: str
    provenance: ResponseProvenance
    request_hash: str | None = None


class OrderedReplayTable:
    def __init__(self, entries: list[OrderedResponse], *, capture: bool = False) -> None:
        self.entries = entries
        self.capture = capture
        self.calls: list[dict[str, Any]] = []
        self._cursor = 0

    def take(self, task: str, features: Any) -> str:
        if self._cursor >= len(self.entries):
            raise ReplayMismatch(f"replay response exhausted at call {self._cursor}: {task}")
        entry = self.entries[self._cursor]
        actual_hash = feature_hash(features)
        if task != entry.task:
            raise ReplayMismatch(
                f"unexpected replay task at call {self._cursor}: expected {entry.task!r}, got {task!r}"
            )
        if entry.request_hash is not None and actual_hash != entry.request_hash:
            raise ReplayMismatch(
                f"unexpected replay features at call {self._cursor}: expected {entry.request_hash}, got {actual_hash}"
            )
        if self.capture and entry.request_hash is None:
            self.entries[self._cursor] = OrderedResponse(entry.task, entry.payload, entry.provenance, actual_hash)
        self.calls.append({"ordinal": self._cursor, "task": task, "feature_hash": actual_hash,
                           "feature_preview": str(features)[:120], "payload_preview": entry.payload[:100]})
        self._cursor += 1
        return entry.payload

    def assert_consumed(self) -> None:
        if self._cursor != len(self.entries):
            raise ReplayMismatch(f"replay responses were not consumed: {len(self.entries) - self._cursor} remaining")

