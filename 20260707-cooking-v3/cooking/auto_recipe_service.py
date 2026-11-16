"""Bridge Auto_Recipe into the FastAPI application without duplicating pipeline logic."""

from __future__ import annotations

import importlib
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parent
PROJECT_ROOT = ROOT.parent
AUTO_RECIPE_ROOT = PROJECT_ROOT / "Auto_Recipe"
AUTO_DATA_ROOT = AUTO_RECIPE_ROOT / "data"
AUTO_INPUT_DIR = AUTO_DATA_ROOT / "input"
AUTO_REFINED_DIR = AUTO_DATA_ROOT / "refined"
AUTO_OUTPUT_DIR = AUTO_DATA_ROOT / "output"
AUTO_REVIEW_DIR = AUTO_DATA_ROOT / "review"
AUTO_FAILED_DIR = AUTO_DATA_ROOT / "failed"
SUPPORTED_INPUT_SUFFIXES = {".txt", ".md", ".json"}


def _ensure_auto_recipe_imports() -> None:
    if not AUTO_RECIPE_ROOT.is_dir():
        raise RuntimeError(f"Auto_Recipe directory not found: {AUTO_RECIPE_ROOT}")
    path = str(AUTO_RECIPE_ROOT)
    if path not in sys.path:
        sys.path.insert(0, path)


def _module(name: str):
    _ensure_auto_recipe_imports()
    return importlib.import_module(name)


def _read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _safe_child(directory: Path, filename: str, suffixes: set[str] | None = None) -> Path:
    if not filename or Path(filename).name != filename:
        raise ValueError("Invalid filename")
    path = (directory / filename).resolve()
    if path.parent != directory.resolve():
        raise ValueError("Invalid file path")
    if suffixes and path.suffix.lower() not in suffixes:
        raise ValueError(f"Unsupported file type: {path.suffix}")
    if not path.is_file():
        raise FileNotFoundError(filename)
    return path


def _timestamp(path: Path) -> str:
    return datetime.fromtimestamp(path.stat().st_mtime).isoformat(timespec="seconds")


def _output_summary(path: Path) -> dict:
    data = _read_json(path)
    abstracts = data.get("abstracts", {})
    steps = data.get("steps", {})
    return {
        "filename": path.name,
        "dish_id": data.get("dish", {}).get("dish_id", ""),
        "name": data.get("dish", {}).get("name", path.stem),
        "tags": len(data.get("tags", [])),
        "phases": len(data.get("phases", [])),
        "abstracts": sum(len(items) for items in abstracts.values()),
        "steps": sum(len(items) for items in steps.values()),
        "updated_at": _timestamp(path),
    }


def _queue_summary(path: Path, queue_type: str) -> dict:
    data = _read_json(path)
    summary = {
        "filename": path.name,
        "dish_id": data.get("dish_id", ""),
        "status": data.get("status", ""),
        "updated_at": _timestamp(path),
    }
    if queue_type == "review":
        summary["issues"] = data.get("issues", [])
    else:
        summary.update({
            "stage": data.get("stage", ""),
            "error_type": data.get("error_type", ""),
            "error_message": data.get("error_message", ""),
        })
    return summary


def get_overview() -> dict:
    for directory in (AUTO_INPUT_DIR, AUTO_REFINED_DIR, AUTO_OUTPUT_DIR, AUTO_REVIEW_DIR, AUTO_FAILED_DIR):
        directory.mkdir(parents=True, exist_ok=True)

    refined_inputs = [
        {
            "filename": path.name,
            "size": path.stat().st_size,
            "updated_at": _timestamp(path),
            "source": "refined",
            "input_type": "structured_json",
        }
        for path in sorted(AUTO_REFINED_DIR.glob("*_refined.json"), key=lambda item: item.stat().st_mtime, reverse=True)
    ]
    # Raw uploads are source records only. The work queue exposes the refined
    # JSON artifacts so the structural pipeline cannot accidentally re-run LLM
    # refinement on the original file.
    for item in refined_inputs:
        try:
            item["name"] = _read_json(AUTO_REFINED_DIR / item["filename"]).get("name", "")
        except (OSError, ValueError, TypeError):
            item["name"] = ""
    inputs = refined_inputs
    outputs = [
        _output_summary(path)
        for path in sorted(AUTO_OUTPUT_DIR.glob("*.json"), key=lambda item: item.stat().st_mtime, reverse=True)
    ]
    reviews = [
        summary
        for path in sorted(AUTO_REVIEW_DIR.glob("*.json"), key=lambda item: item.stat().st_mtime, reverse=True)
        if (summary := _queue_summary(path, "review")).get("status") != "resolved"
    ]
    failures = [
        _queue_summary(path, "failed")
        for path in sorted(AUTO_FAILED_DIR.glob("*.json"), key=lambda item: item.stat().st_mtime, reverse=True)
    ]

    config = _read_json(AUTO_RECIPE_ROOT / "config" / "config.json")
    channels = config.get("llm", {}).get("channels", {})
    task_mapping = config.get("llm", {}).get("task_mapping", {})
    return {
        "available": True,
        "inputs": inputs,
        "outputs": outputs,
        "reviews": reviews,
        "failures": failures,
        "llm": {
            "channels": [
                {
                    "name": name,
                    "model": channel.get("model", ""),
                    "protocol": channel.get("protocol", ""),
                    "configured": bool(channel.get("api_key")),
                }
                for name, channel in channels.items()
            ],
            "task_mapping": task_mapping,
        },
    }


def get_output(filename: str) -> dict:
    return _read_json(_safe_child(AUTO_OUTPUT_DIR, filename, {".json"}))


def _review_path(dish_id: str) -> Path:
    if not dish_id or any(part in dish_id for part in ("/", "\\", "..")):
        raise ValueError("Invalid dish_id")
    return _safe_child(AUTO_REVIEW_DIR, f"{dish_id}_review.json", {".json"})


def get_review_detail(dish_id: str) -> dict:
    return _read_json(_review_path(dish_id))


def update_review(dish_id: str, structured: dict, note: str = "", *, resolved: bool = False) -> dict:
    if not isinstance(structured, dict):
        raise ValueError("structured must be an object")
    path = _review_path(dish_id)
    review = _read_json(path)
    review["structured"] = structured
    review["status"] = "resolved" if resolved else "pending_review"
    resolution = review.get("resolution") if isinstance(review.get("resolution"), dict) else {}
    resolution["note"] = str(note or "")
    review["resolution"] = resolution
    path.write_text(json.dumps(review, ensure_ascii=False, indent=2), encoding="utf-8")
    return review


def approve_review(dish_id: str, structured: dict | None = None, note: str = "") -> dict:
    review = get_review_detail(dish_id)
    current = review.get("structured") if structured is None else structured
    return update_review(dish_id, current, note, resolved=True)


def _enrich_pipeline_result(result: dict) -> dict:
    enriched = dict(result)
    if result.get("status") == "ok" and result.get("output_path"):
        output_path = Path(result["output_path"])
        enriched["output_filename"] = output_path.name
        enriched["final_json"] = _read_json(output_path)
    elif result.get("status") == "pending_review" and result.get("review_path"):
        review_path = Path(result["review_path"])
        enriched["review_filename"] = review_path.name
        enriched["review"] = _read_json(review_path)
    elif result.get("status") == "failed" and result.get("failed_path"):
        failed_path = Path(result["failed_path"])
        enriched["failed_filename"] = failed_path.name
        enriched["failure"] = _read_json(failed_path)
    elif result.get("status") == "refined" and result.get("refined_path"):
        refined_path = Path(result["refined_path"])
        enriched["refined_filename"] = refined_path.name
        enriched["refined_recipe"] = _read_json(refined_path)
    return enriched


def run_pipeline_request(payload: dict) -> dict:
    runner = _module("pipeline.runner")
    source = payload.get("source", "content")
    input_type = payload.get("input_type", "text")
    if input_type not in {"text", "markdown", "structured_json"}:
        raise ValueError("input_type must be text, markdown, or structured_json")

    if source == "file":
        path = _safe_child(AUTO_INPUT_DIR, str(payload.get("filename", "")), SUPPORTED_INPUT_SUFFIXES)
        result = runner.run_pipeline(file_path=str(path), input_type=input_type)
    elif source == "refined":
        path = _safe_child(AUTO_REFINED_DIR, str(payload.get("filename", "")), {".json"})
        result = runner.run_from_refined(str(path))
    elif source == "content":
        content: Any = payload.get("content")
        if input_type == "structured_json" and isinstance(content, str):
            content = json.loads(content)
        if content is None or content == "":
            raise ValueError("Recipe content is required")
        result = runner.run_pipeline(raw_content=content, input_type=input_type)
    else:
        raise ValueError("source must be content, file, or refined")
    return _enrich_pipeline_result(result)


def stage_uploaded_recipe(filename: str, content: bytes) -> dict:
    """Persist the source and immediately produce the refined recipe artifact."""
    if not filename or Path(filename).name != filename:
        raise ValueError("Invalid filename")
    suffix = Path(filename).suffix.lower()
    if suffix not in SUPPORTED_INPUT_SUFFIXES:
        raise ValueError(f"Unsupported file type: {suffix}")

    AUTO_INPUT_DIR.mkdir(parents=True, exist_ok=True)
    input_path = AUTO_INPUT_DIR / filename
    input_path.write_bytes(content)
    input_type = {".json": "structured_json", ".md": "markdown", ".txt": "text"}[suffix]
    runner = _module("pipeline.runner")
    result = runner.prepare_refined_recipe(file_path=str(input_path), input_type=input_type)
    enriched = _enrich_pipeline_result(result)
    return {
        **enriched,
        "input_filename": filename,
        "input_type": input_type,
        "size": len(content),
    }


def resume_review(dish_id: str) -> dict:
    if not dish_id or any(part in dish_id for part in ("/", "\\", "..")):
        raise ValueError("Invalid dish_id")
    runner = _module("pipeline.runner")
    return _enrich_pipeline_result(runner.resume_from_review(dish_id))


def build_device_preview(filename: str, device_type: str = "robot") -> dict:
    if device_type not in {"robot", "steam_roast"}:
        raise ValueError("Invalid device_type")
    final_json = get_output(filename)
    if device_type == "steam_roast":
        mapper = _module("storage.midea_function_mapper")
        workflow = mapper.build_midea_workflow(final_json)
        return {
            "device_type": "steam_roast",
            "filename": filename,
            "dish": final_json.get("dish", {}),
            "workflow_steps": workflow["cooking_workflow"],
            "warnings": workflow["warnings"],
            "text": mapper.generate_midea_json_text(workflow),
        }
    mapper = _module("storage.robot_function_mapper")
    plan = mapper.build_robot_plan(final_json)
    calls = plan["calls"]
    return {
        "device_type": "robot",
        "filename": filename,
        "dish": final_json.get("dish", {}),
        "calls": calls,
        "warnings": plan["warnings"],
        "text": "\n".join(calls),
    }


def build_robot_preview(filename: str) -> dict:
    """Backward-compatible robot preview."""
    return build_device_preview(filename, "robot")


def import_output_to_graph(filename: str) -> dict:
    path = _safe_child(AUTO_OUTPUT_DIR, filename, {".json"})
    importer = _module("storage.graph_importer")
    return importer.import_final_json_file(str(path))


def write_process_artifact(filename: str) -> dict:
    """Write a human-readable complete process file beside the graph JSON."""
    path = _safe_child(AUTO_OUTPUT_DIR, filename, {".json"})
    data = _read_json(path)
    dish = data.get("dish", {})
    lines = [f"# {dish.get('name', '未命名菜谱')}", "", f"菜品 ID：{dish.get('dish_id', '')}", "", "## 食材与调料", ""]
    for item in data.get("ingredients", []):
        amount = item.get("amount")
        unit = item.get("unit", "")
        lines.append(f"- {item.get('name', '')}：{amount if amount is not None else '适量'}{unit}")
    lines += ["", "## 完整工艺流程", ""]
    abstracts = data.get("abstracts", {})
    steps = data.get("steps", {})
    for phase in sorted(data.get("phases", []), key=lambda value: value.get("ord", 0)):
        ord_ = str(phase.get("ord", ""))
        lines += [f"### {ord_}. {phase.get('name', '')}", phase.get("description", ""), ""]
        for index, abstract in enumerate(abstracts.get(ord_, [])):
            abstract_id = f"{dish.get('dish_id')}_ph{ord_}_ab{index}"
            lines += [f"#### {abstract.get('name', f'抽象步骤 {index + 1}')}", ""]
            for step in steps.get(abstract_id, []):
                lines.append(f"1. {step.get('name', '')}")
                if step.get("actions"):
                    lines.append(f"   - 动作：{'、'.join(step['actions'])}")
                if step.get("times"):
                    lines.append(f"   - 时间：{'、'.join(map(str, step['times']))}")
                lines.append(f"   - 状态：{step.get('input_state', {}).get('name', '未标注')} → {step.get('output_state', {}).get('name', '未标注')}")
            lines.append("")
    out = path.with_name(path.stem.replace("_graph", "") + "_process.md")
    out.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
    return {"filename": out.name, "path": str(out)}


def write_svg_artifact(filename: str, svg: str) -> dict:
    """Persist the rendered Neo4j graph SVG beside the pipeline JSON."""
    path = _safe_child(AUTO_OUTPUT_DIR, filename, {".json"})
    out = path.with_name(path.stem.replace("_graph", "") + "_graph.svg")
    out.write_text(svg, encoding="utf-8")
    return {"filename": out.name, "path": str(out)}
