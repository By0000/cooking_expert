from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import copy
from importlib.resources import files
import json
from pathlib import Path
from typing import Any, Callable, Literal

from cooking.cdm.canonical import CanonicalRecipe, canonical_dict
from cooking.cdm.process_ir import StandardProcessIR
from cooking.cdm.types import model_dict
from cooking.core.config import load_toml
from cooking.infra.canonical import content_hash
from cooking.llm.gateway import LLMGateway

from .builder import build_skeleton
from .validator import StandardProcessError, validate_standard_process

BUILDER_VERSION = "v2.4.0"
_FILLABLE_FIELDS = ("name", "params", "inputs", "outputs", "constraints", "metadata")
_STRUCTURAL_FIELDS = ("function_id", "level", "kind", "source_ref", "children")


@dataclass(frozen=True)
class ProcessBuildResult:
    status: Literal["built", "disabled"]
    process: StandardProcessIR | None
    metadata: dict[str, Any] | None
    fallback_output: Any = None

    def to_dict(self) -> dict[str, Any] | None:
        return model_dict(self.process) if self.process is not None else None


def process_build_enabled() -> bool:
    config = load_toml("app.toml")
    return bool(config.get("features", {}).get("process_build", False))


def process_llm_fill_enabled() -> bool:
    return bool(load_toml('app.toml').get('features', {}).get('process_llm_fill', True))


def build_process(
    canonical: CanonicalRecipe,
    *,
    source_graph_ref: str | None = None,
    generated_at: str | None = None,
    use_llm: bool = False,
    gateway: LLMGateway | None = None,
    max_retry: int | None = None,
) -> ProcessBuildResult:
    """Convert a Compiler Canonical result to Standard Process IR plus sidecar metadata."""
    graph_ref = source_graph_ref or canonical.source_ref or f"canonical:{canonical.recipe_id}"
    document = build_skeleton(canonical, graph_ref)
    llm_metadata = None
    generation_mode = 'deterministic'
    if use_llm:
        try:
            document, llm_metadata = _fill_with_llm(document, canonical, gateway or LLMGateway(),
                max_retry=int(load_toml('app.toml').get('limits', {}).get('max_llm_retry', 2)) if max_retry is None else max_retry)
            generation_mode = 'llm'
        except Exception as exc:
            generation_mode = 'deterministic_fallback'
            llm_metadata = {'error': f'标准工艺模型填充失败：{type(exc).__name__}；保留确定性骨架'}
    validate_standard_process(document, canonical)
    process = StandardProcessIR(
        schema_version="V1.2",
        dish_id=canonical.recipe_id,
        recipe_name=canonical.name,
        source_graph_ref=graph_ref,
        tags=canonical.tags,
        ingredients=canonical.ingredients,
        root_function=document["root_function"],
    )
    payload = model_dict(process)
    validate_standard_process(payload, canonical)
    metadata = {
        "recipe_id": canonical.recipe_id,
        "schema_version": "V1.2",
        "generated_at": generated_at or datetime.now(timezone.utc).isoformat(),
        "builder_version": BUILDER_VERSION,
        "canonical_hash": content_hash(canonical_dict(canonical)),
        "source_hash": canonical.provenance.source_hash,
        "source_ref": canonical.source_ref or None,
        "provenance_stages": model_dict(canonical.provenance.stages),
        "node_counts": _count_nodes(payload["root_function"]),
        "diagnostics": [model_dict(item) for item in canonical.diagnostics],
        "generation_mode": generation_mode,
        "llm": llm_metadata,
    }
    return ProcessBuildResult("built", process, metadata)


def _fill_with_llm(
    skeleton: dict[str, Any],
    canonical: CanonicalRecipe,
    gateway: LLMGateway,
    *,
    max_retry: int,
) -> tuple[dict[str, Any], dict[str, str]]:
    system = files("cooking.process").joinpath("prompts/fill.system.md").read_text(encoding="utf-8")
    prompt = json.dumps({"skeleton": skeleton, "fillable_fields": _FILLABLE_FIELDS}, ensure_ascii=False)
    last_error: Exception | None = None
    for attempt in range(max_retry + 1):
        retry_prompt = prompt if attempt == 0 else f"{prompt}\nPrevious candidate was rejected: {last_error}"
        try:
            response = gateway.complete('standard_process', [{'role': 'system', 'content': system}, {'role': 'user', 'content': retry_prompt}])
            candidate = json.loads(response.text)
            _assert_structure_preserved(skeleton, candidate)
            merged = _merge_fillable(skeleton, candidate)
            validate_standard_process(merged, canonical)
            return merged, {"provider": response.provider, "model": response.model}
        except Exception as exc:
            last_error = exc
    raise StandardProcessError(f"Standard Process LLM filling exhausted retries: {last_error}") from last_error


def _assert_structure_preserved(skeleton: dict[str, Any], candidate: Any) -> None:
    if not isinstance(candidate, dict):
        raise StandardProcessError("LLM candidate must be a JSON object")
    for key in ("schema_version", "dish_id", "recipe_name", "source_graph_ref", "tags", "ingredients"):
        if candidate.get(key) != skeleton[key]:
            raise StandardProcessError(f"LLM modified protected field: {key}")

    def structure(node: dict[str, Any]) -> tuple[Any, ...]:
        return tuple(
            tuple(structure(child) for child in node.get("children", [])) if key == "children" else node.get(key)
            for key in _STRUCTURAL_FIELDS
        )

    if structure(candidate.get("root_function", {})) != structure(skeleton["root_function"]):
        raise StandardProcessError("LLM modified protected process-tree structure")


def _merge_fillable(skeleton: dict[str, Any], candidate: dict[str, Any]) -> dict[str, Any]:
    merged = copy.deepcopy(skeleton)

    def merge(expected: dict[str, Any], received: dict[str, Any]) -> None:
        for field in _FILLABLE_FIELDS:
            if field in received:
                expected[field] = copy.deepcopy(received[field])
        for expected_child, received_child in zip(expected["children"], received["children"]):
            merge(expected_child, received_child)

    merge(merged["root_function"], candidate["root_function"])
    return merged


def build_from_compile_result(
    result: Any,
    *,
    enabled: bool | None = None,
    legacy_fallback: Callable[[Any], Any] | None = None,
    source_graph_ref: str | None = None,
) -> ProcessBuildResult:
    """Integrate the process builder with CompileResult while retaining a rollback hook."""
    use_process = process_build_enabled() if enabled is None else enabled
    if not use_process:
        fallback_output = legacy_fallback(result) if legacy_fallback is not None else None
        return ProcessBuildResult("disabled", None, None, fallback_output)
    if getattr(result, "status", None) != "ok" or getattr(result, "canonical", None) is None:
        raise ValueError("Standard Process requires a successful Compiler result with Canonical Recipe IR")
    return build_process(result.canonical, source_graph_ref=source_graph_ref, use_llm=process_llm_fill_enabled())


def write_process_result(result: ProcessBuildResult, output_dir: str | Path) -> tuple[Path, Path]:
    if result.status != "built" or result.process is None or result.metadata is None:
        raise ValueError("only a built Standard Process result can be written")
    destination = Path(output_dir)
    destination.mkdir(parents=True, exist_ok=True)
    process_path = destination / f"{result.process.dish_id}_standard.json"
    metadata_path = destination / f"{result.process.dish_id}_standard.meta.json"
    process_tmp = process_path.with_suffix(process_path.suffix + ".tmp")
    metadata_tmp = metadata_path.with_suffix(metadata_path.suffix + ".tmp")
    process_tmp.write_text(json.dumps(result.to_dict(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    metadata_tmp.write_text(json.dumps(result.metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    process_tmp.replace(process_path)
    metadata_tmp.replace(metadata_path)
    return process_path, metadata_path


def _count_nodes(root: dict[str, Any]) -> dict[str, int]:
    counts = {"L0": 0, "L2": 0, "L3": 0, "L4": 0}
    stack = [root]
    while stack:
        node = stack.pop()
        counts[node["level"]] += 1
        stack.extend(node["children"])
    return counts
