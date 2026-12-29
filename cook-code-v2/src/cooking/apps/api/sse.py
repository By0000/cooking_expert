from __future__ import annotations

import json
import queue
import threading
from collections.abc import Callable, Iterator
from typing import Any

from cooking.compiler.pipeline import CompileResult, STAGES
from cooking.core.config import load_toml

V2_CORE_SSE_CONTRACT = "v2-core-sse/1"
_ACTIVE_LOCK = threading.Lock()
_ACTIVE_COMPILATIONS = 0


def compile_events(compile_call: Callable[..., CompileResult], *, job_id: str, recipe_id: str) -> Iterator[str]:
    """Emit V2 Core SSE v1; this contract is not the legacy 5001 wire format."""
    global _ACTIVE_COMPILATIONS
    yield _event("start", {"contract": V2_CORE_SSE_CONTRACT, "job_id": job_id, "recipe_id": recipe_id, "stages": list(STAGES)})
    limit = int(load_toml("app.toml").get("limits", {}).get("max_concurrency", 2))
    with _ACTIVE_LOCK:
        if _ACTIVE_COMPILATIONS >= max(1, limit):
            yield _event("error", {"contract": V2_CORE_SSE_CONTRACT, "message": "Compiler concurrency limit reached", "code": "overloaded", "stage": "start"})
            return
        _ACTIVE_COMPILATIONS += 1
    messages: queue.Queue[tuple[str, Any]] = queue.Queue()

    def run() -> None:
        try:
            result = compile_call(on_progress=lambda stage, progress: messages.put(("progress", {"contract": V2_CORE_SSE_CONTRACT, "stage": stage, "progress": progress, "message": stage})))
            messages.put(("result", result))
        except Exception as exc:
            messages.put(("exception", exc))
        finally:
            global _ACTIVE_COMPILATIONS
            with _ACTIVE_LOCK:
                _ACTIVE_COMPILATIONS -= 1

    threading.Thread(target=run, daemon=True).start()
    try:
        while True:
            kind, value = messages.get()
            if kind == "progress":
                yield _event("progress", value)
                continue
            if kind == "exception":
                exc = value
                yield _event("error", {"contract": V2_CORE_SSE_CONTRACT, "message": str(exc), "code": type(exc).__name__, "stage": "compile"})
                return
            result = value
            break
        if result.status == "failed":
            failure = result.failure or {}
            yield _event("error", {"contract": V2_CORE_SSE_CONTRACT, "message": failure.get("error_message", "Compilation failed"), "code": failure.get("error_type", "CompilerError"), "stage": result.stage})
            return
        if result.status == "pending_review":
            yield _event("review_required", {"contract": V2_CORE_SSE_CONTRACT, "status": "pending_review", "stage": result.stage, "review": result.review})
            return
        yield _event("complete", {"contract": V2_CORE_SSE_CONTRACT, "final_json": result.final_json or {}})
    except Exception as exc:
        yield _event("error", {"contract": V2_CORE_SSE_CONTRACT, "message": str(exc), "code": type(exc).__name__, "stage": "compile"})


def _event(name: str, payload: dict[str, Any]) -> str:
    return f"event: {name}\ndata: {json.dumps(payload, ensure_ascii=False, separators=(',', ':'))}\n\n"
