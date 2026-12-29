from __future__ import annotations

from dataclasses import asdict, dataclass, field, replace
from collections.abc import Callable
from datetime import datetime, timezone
import hashlib
import re
from typing import Any, Literal

from cooking.cdm.canonical import CanonicalRecipe
from cooking.cdm.lifecycle import as_refined, as_standardized, as_structured, legacy_recipe
from cooking.cdm.types import Provenance, ProvenanceStage
from cooking.compiler.canonicalize import to_canonical
from cooking.compiler.finalize import assemble_final_json
from cooking.cdm.legacy_graph import validate_legacy_graph_json, to_legacy_graph_json
from cooking.compiler.adapters.base import RecipeDraft
from cooking.compiler.stages.adapt import adapt
from cooking.compiler.stages.refine import refine_recipe
from cooking.compiler.stages.standardize import standardize
from cooking.compiler.stages.structure import structure_recipe
from cooking.compiler.stages.validate import validate_recipe_graph
from cooking.compiler.review.failed_queue import failed_record
from cooking.compiler.review.queue import review_record
from cooking.infra.canonical import content_hash
from cooking.core.config import load_toml
from cooking.core.errors import ConfigurationError
from cooking.core.timeouts import stage_timeout

STAGES = ("adapt", "standardize", "refine", "structure", "validate")


@dataclass(frozen=True)
class CompileResult:
    status: Literal["ok", "pending_review", "failed"]
    stage: str
    canonical: CanonicalRecipe | None = None
    final_json: dict[str, Any] | None = None
    diagnostics: list[dict[str, Any]] = field(default_factory=list)
    review: dict[str, Any] | None = None
    failure: dict[str, Any] | None = None
    standard_process: dict[str, Any] | None = None
    process_metadata: dict[str, Any] | None = None
    refined: dict[str, Any] | None = None
    refined_revision: int | None = None

    @property
    def issues(self) -> list[dict[str, Any]]:
        return self.diagnostics


def compile_recipe(*, raw_content=None, input_type: str = "", file_path: str = "", recipe_id: str | None = None, source_ref: str = "", provenance: Provenance | None = None, max_retry: int | None = None, on_progress: Callable[[str, float], None] | None = None) -> CompileResult:
    """Compile without persistence; callers own storage and human-review workflows."""
    retry_limit = _max_retry() if max_retry is None else max_retry
    stage = "adapt"
    dish_id = "unknown"
    draft: RecipeDraft | None = None
    recipe: dict[str, Any] = {}
    refined: dict[str, Any] = {}
    structured: dict[str, Any] = {}
    try:
        source_provenance = provenance or _source_provenance(raw_content, file_path)
        draft = adapt(file_path=file_path, raw_content=raw_content, input_type=input_type, **({"source_ref": source_ref} if source_ref else {}))
        source_provenance = _append_stage(source_provenance, "adapt", source_provenance.source_hash, content_hash(asdict(draft)))
        _progress(on_progress, "adapt")
        stage = "standardize"
        with stage_timeout("standardize", _stage_timeout()):
            recipe = legacy_recipe(as_standardized(standardize(draft, max_retry=retry_limit, **({"recipe_id": recipe_id} if recipe_id else {}))))
        source_provenance = _append_stage(source_provenance, "standardize", content_hash(asdict(draft)), content_hash(recipe))
        _progress(on_progress, stage)
        dish_id = recipe["dish_id"]
        stage = "refine"
        with stage_timeout("refine", _stage_timeout()):
            refined = legacy_recipe(as_refined(refine_recipe(recipe, max_retry=retry_limit)))
        if source_ref:
            refined["_source_ref"] = source_ref
        source_provenance = _append_stage(source_provenance, "refine", content_hash(recipe), content_hash(refined))
        _progress(on_progress, stage)
        stage = "structure"
        with stage_timeout("structure", _stage_timeout()):
            structured = structure_recipe(refined, max_retry=retry_limit)
        source_provenance = _append_stage(source_provenance, "structure", content_hash(refined), content_hash(structured))
        _progress(on_progress, stage)
        stage = "validate"
        issues = validate_recipe_graph(structured)
        source_provenance = _append_stage(source_provenance, "validate", content_hash(structured), content_hash([issue.to_dict() for issue in issues]))
        _progress(on_progress, stage)
        diagnostics = [issue.to_dict() for issue in issues]
        errors = [item for item in diagnostics if item["severity"] == "error"]
        if errors:
            return CompileResult("pending_review", stage, diagnostics=diagnostics, review=review_record(dish_id, refined, structured, diagnostics, _provenance_dict(source_provenance)))
        as_structured(structured, refined)
        return _finalize_result(refined, structured, diagnostics, source_provenance)
    except Exception as exc:
        context = _failure_context(stage, draft, raw_content, input_type, file_path, recipe, refined, structured)
        failure = failed_record(dish_id, stage, exc, context)
        return CompileResult("failed", stage, failure=_redact(failure))


def prepare_refined_recipe(*, raw_content=None, input_type: str = "", file_path: str = "", recipe_id: str | None = None, source_ref: str = "", provenance: Provenance | None = None, max_retry: int | None = None, on_progress=None) -> dict[str, Any]:
    """Run adapt/standardize/refine only and return an in-memory replayable payload."""
    retry_limit = _max_retry() if max_retry is None else max_retry
    source_provenance = provenance or _source_provenance(raw_content, file_path)
    draft = adapt(file_path=file_path, raw_content=raw_content, input_type=input_type, **({"source_ref": source_ref} if source_ref else {}))
    source_provenance = _append_stage(source_provenance, "adapt", source_provenance.source_hash, content_hash(asdict(draft)))
    _progress(on_progress, "adapt")
    with stage_timeout("standardize", _stage_timeout()):
        standardized = as_standardized(standardize(draft, max_retry=retry_limit, **({"recipe_id": recipe_id} if recipe_id else {})))
    source_provenance = _append_stage(source_provenance, "standardize", content_hash(asdict(draft)), content_hash(asdict(standardized)))
    _progress(on_progress, "standardize")
    with stage_timeout("refine", _stage_timeout()):
        refined = as_refined(refine_recipe(legacy_recipe(standardized), max_retry=retry_limit))
    source_provenance = _append_stage(source_provenance, "refine", content_hash(asdict(standardized)), content_hash(asdict(refined)))
    _progress(on_progress, "refine")
    recipe_payload = legacy_recipe(refined)
    if source_ref:
        recipe_payload["_source_ref"] = source_ref
    recipe_payload["_source_provenance"] = _provenance_dict(source_provenance)
    return {"draft": asdict(draft), "recipe": recipe_payload, "provenance": _provenance_dict(source_provenance)}


def run_from_refined(refined_recipe: dict[str, Any], *, provenance: Provenance | None = None, max_retry: int | None = None, on_progress: Callable[[str, float], None] | None = None) -> CompileResult:
    """Continue from a validated refined payload without rerunning LLM stages."""
    provenance = provenance or _provenance_from_dict(refined_recipe.get("_source_provenance"))
    if provenance is None:
        raise ValueError("source provenance is required when resuming from refined data")
    refined = legacy_recipe(as_refined(refined_recipe))
    return _run_structure_and_finalize(refined, provenance=provenance, max_retry=_max_retry() if max_retry is None else max_retry, on_progress=on_progress)


def resume_from_review(reviewed: dict[str, Any], *, provenance: Provenance | None = None, on_progress: Callable[[str, float], None] | None = None) -> CompileResult:
    """Revalidate a human-resolved review payload; never calls earlier LLM stages."""
    if reviewed.get("status") != "resolved":
        raise ValueError("review payload must be marked resolved before resume")
    provenance = provenance or _provenance_from_dict(reviewed.get("provenance"))
    if provenance is None:
        raise ValueError("source provenance is missing from the review payload")
    refined = legacy_recipe(as_refined(reviewed["recipe"]))
    structured = reviewed["structured"]
    issues = validate_recipe_graph(structured)
    diagnostics = [issue.to_dict() for issue in issues]
    provenance = _append_stage(provenance, "validate", content_hash(structured), content_hash(diagnostics))
    if any(item["severity"] == "error" for item in diagnostics):
        return CompileResult("pending_review", "validate", diagnostics=diagnostics, review=review_record(refined["dish_id"], refined, structured, diagnostics, _provenance_dict(provenance)))
    as_structured(structured, refined)
    _progress(on_progress, "validate")
    return _finalize_result(refined, structured, diagnostics, provenance)


def _run_structure_and_finalize(refined: dict[str, Any], *, provenance: Provenance | None, max_retry: int, on_progress: Callable[[str, float], None] | None) -> CompileResult:
    dish_id = refined.get("dish_id", "unknown")
    structured: dict[str, Any] = {}
    stage = "structure"
    try:
        with stage_timeout("structure", _stage_timeout()):
            structured = structure_recipe(refined, max_retry=max_retry)
        provenance = _append_stage(provenance, "structure", content_hash(refined), content_hash(structured))
        _progress(on_progress, stage)
        stage = "validate"
        issues = validate_recipe_graph(structured)
        diagnostics = [issue.to_dict() for issue in issues]
        provenance = _append_stage(provenance, "validate", content_hash(structured), content_hash(diagnostics))
        if any(item["severity"] == "error" for item in diagnostics):
            return CompileResult("pending_review", stage, diagnostics=diagnostics, review=review_record(dish_id, refined, structured, diagnostics, _provenance_dict(provenance)))
        as_structured(structured, refined)
        _progress(on_progress, stage)
        result = _finalize_result(refined, structured, diagnostics, provenance)
        if on_progress is not None:
            on_progress("finalize", 1.0)
            if result.process_metadata is not None:
                _progress(on_progress, 'process')
        return result
    except Exception as exc:
        return CompileResult("failed", stage, failure=_redact(failed_record(dish_id, stage, exc, {"recipe": refined, "structured": structured})))


def _finalize_result(refined: dict[str, Any], structured: dict[str, Any], diagnostics: list[dict[str, Any]], provenance: Provenance) -> CompileResult:
    final_json = assemble_final_json(refined, structured)
    errors = validate_legacy_graph_json(final_json)
    if errors:
        diagnostics = [*diagnostics, *[{"severity": "error", "stage": "validate", "message": message,
                                       "context": {"code": "legacy_graph_invalid"}} for message in errors]]
        return CompileResult("pending_review", "validate", diagnostics=diagnostics,
                             review=review_record(refined["dish_id"], refined, structured, diagnostics, _provenance_dict(provenance)))
    final_json = to_legacy_graph_json(final_json)
    provenance = _append_stage(provenance, "finalize", content_hash(structured), content_hash(final_json))
    canonical = to_canonical(final_json, provenance, diagnostics)
    if refined.get("_source_ref"):
        canonical = replace(canonical, source_ref=refined["_source_ref"])
    process_payload = None
    process_metadata = None
    if load_toml("app.toml").get("features", {}).get("process_build", False):
        from cooking.process.service import build_process, process_llm_fill_enabled

        process_result = build_process(canonical, use_llm=process_llm_fill_enabled())
        process_payload = process_result.to_dict()
        process_metadata = process_result.metadata
    return CompileResult(
        "ok", "complete", canonical, final_json, diagnostics,
        standard_process=process_payload,
        process_metadata=process_metadata,
        refined={**refined, "_source_provenance": _provenance_dict(provenance)},
    )


def _source_provenance(raw_content: Any, file_path: str) -> Provenance:
    if raw_content is not None:
        source_hash = content_hash(raw_content)
    elif file_path:
        with open(file_path, "rb") as stream:
            source_hash = "sha256:" + hashlib.sha256(stream.read()).hexdigest()
    else:
        raise ValueError("source provenance cannot be established: provide raw_content, file_path, or explicit provenance")
    return Provenance("v2", [], source_hash)


def _provenance_dict(provenance: Provenance) -> dict[str, Any]:
    return asdict(provenance)


def _provenance_from_dict(value: Any) -> Provenance | None:
    if not isinstance(value, dict):
        return None
    try:
        return Provenance(
            compiler_version=str(value["compiler_version"]),
            stages=[_stage_from_dict(item) for item in value["stages"]],
            source_hash=str(value["source_hash"]),
        )
    except (KeyError, TypeError):
        return None


def _stage_from_dict(value: Any) -> ProvenanceStage:
    if not isinstance(value, dict):
        raise TypeError("provenance stage must be an object")
    return ProvenanceStage(
        stage=str(value["stage"]),
        at=str(value["at"]),
        input_hash=str(value["input_hash"]),
        output_hash=str(value["output_hash"]),
        llm=None,
    )


def _append_stage(provenance: Provenance, stage: str, input_hash: str, output_hash: str) -> Provenance:
    record = ProvenanceStage(stage, datetime.now(timezone.utc).isoformat(), input_hash, output_hash)
    return replace(provenance, stages=[*provenance.stages, record])


def _max_retry() -> int:
    return int(load_toml("app.toml").get("limits", {}).get("max_llm_retry", 2))


def _stage_timeout() -> float:
    return float(load_toml("app.toml").get("future_limits", {}).get("stage_timeout_seconds", 120))


def _failure_context(stage: str, draft: RecipeDraft | None, raw_content: Any, input_type: str, file_path: str, recipe: dict, refined: dict, structured: dict) -> dict[str, Any]:
    if stage == "adapt":
        source = file_path or ("raw_content" if raw_content is not None else "unspecified")
        return {"input_source": source if source == "raw_content" else source.rsplit("/", 1)[-1].rsplit("\\", 1)[-1], "input_type": input_type}
    if stage == "standardize":
        return {"draft": _redact(asdict(draft)) if draft is not None else None}
    if stage == "refine":
        return {"recipe": _redact(recipe)}
    if stage == "structure":
        return {"recipe": _redact(refined)}
    return {"structured": _redact(structured)}


def _redact(value: Any) -> Any:
    if isinstance(value, dict):
        return {key: "[REDACTED]" if any(term in str(key).lower() for term in ("api_key", "password", "token", "secret", "authorization")) else _redact(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_redact(item) for item in value]
    if isinstance(value, str):
        value = re.sub(r"(?i)([\"']?(?:api[_-]?key|password|access[_-]?token|refresh[_-]?token|secret)[\"']?\s*[:=]\s*[\"']?)[^\s,;\"'}]+", r"\1[REDACTED]", value)
        value = re.sub(r"(?i)(authorization[\"']?\s*:\s*[\"']?\s*bearer\s+)[A-Za-z0-9._~+/=-]+", r"\1[REDACTED]", value)
        return re.sub(r"(?i)(https?://)[^/@\s:]+:[^/@\s]+@", r"\1[REDACTED]@", value)
    return value


def _progress(callback: Callable[[str, float], None] | None, stage: str) -> None:
    if callback is not None:
        callback(stage, (STAGES.index(stage) + 1) / len(STAGES) if stage in STAGES else 1.0)
