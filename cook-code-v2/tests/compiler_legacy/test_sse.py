import json
import pytest

from cooking.apps.api.sse import compile_events
from cooking.compiler.pipeline import CompileResult

pytestmark = pytest.mark.evidence_encoder


def _compile(result):
    def run(*, on_progress):
        for index, stage in enumerate(("adapt", "standardize", "refine", "structure", "validate"), 1):
            on_progress(stage, index / 5)
        return result
    return run


def test_sse_success_preserves_start_progress_complete_order():
    result = CompileResult("ok", "complete", final_json={"dish": {"dish_id": "dish_x"}})
    events = [chunk.splitlines()[0].removeprefix("event: ") for chunk in compile_events(_compile(result), job_id="j", recipe_id="r")]
    assert events == ["start", "progress", "progress", "progress", "progress", "progress", "complete"]


def test_sse_failure_preserves_start_progress_error_order():
    result = CompileResult("failed", "structure", failure={"error_type": "ValueError", "error_message": "bad"})
    events = [chunk.splitlines()[0].removeprefix("event: ") for chunk in compile_events(_compile(result), job_id="j", recipe_id="r")]
    assert events == ["start", "progress", "progress", "progress", "progress", "progress", "error"]


def test_sse_payload_identifies_versioned_v2_core_contract():
    chunks = list(compile_events(_compile(CompileResult("failed", "validate", failure={"error_type": "ValueError", "error_message": "bad"})), job_id="j", recipe_id="r"))
    start = json.loads(chunks[0].split("data: ", 1)[1])
    error = json.loads(chunks[-1].split("data: ", 1)[1])
    assert start == {"contract": "v2-core-sse/1", "job_id": "j", "recipe_id": "r", "stages": ["adapt", "standardize", "refine", "structure", "validate"]}
    assert error == {"contract": "v2-core-sse/1", "message": "bad", "code": "ValueError", "stage": "validate"}
