from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
import time
from collections.abc import Iterator

_DEADLINE: ContextVar[float | None] = ContextVar("cooking_stage_deadline", default=None)


class StageTimeoutError(TimeoutError):
    pass


@contextmanager
def stage_timeout(stage: str, seconds: float) -> Iterator[None]:
    token = _DEADLINE.set(time.monotonic() + max(0.001, seconds))
    try:
        yield
        ensure_stage_time(stage)
    finally:
        _DEADLINE.reset(token)


def ensure_stage_time(stage: str) -> None:
    deadline = _DEADLINE.get()
    if deadline is not None and time.monotonic() >= deadline:
        raise StageTimeoutError(f"Compiler stage {stage} exceeded its configured time limit")


def remaining_stage_seconds(default: float) -> float:
    deadline = _DEADLINE.get()
    if deadline is None:
        return default
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise StageTimeoutError("Compiler stage exceeded its configured time limit")
    return min(default, remaining)
