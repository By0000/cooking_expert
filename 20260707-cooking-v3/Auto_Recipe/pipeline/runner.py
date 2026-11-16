"""
流水线主编排器。串联 阶段1适配 -> 阶段2标准化 -> 阶段3精细化 -> 阶段4结构分解
-> 阶段5校验 -> 阶段6人工审核(仅落盘,不阻塞式等待) -> 阶段7输出组装落盘。

失败处理策略（用户决策）：
  - 任何阶段抛异常（含LLM重试耗尽） -> 整份数据落盘到 failed 队列，流水线该菜谱终止，
    不产出降级的 final_json。
  - 阶段5校验出 error 级别 issue -> 落盘到 review 队列，流水线该菜谱在此暂停，
    等待人工修改 review 文件并置为 resolved 后，用 resume_from_review 重新跑完剩余阶段。
  - 只有 warning 级别 issue，或没有 issue -> 直接自动放行到阶段7。

【可升级点】run_pipeline 的返回值里 status 字段（ok/pending_review/failed）就是给未来
上层调度（批处理脚本/未来的Agent）用的统一判定接口；无论后续把review或failed的处理
换成人工还是Agent，这个接口都不需要变。
"""
import json
import logging
from dataclasses import asdict
from pathlib import Path

from config.settings import get_pipeline_option, ensure_data_dirs
from pipeline.stages import stage_adapt, stage_standardize, stage_refine, stage_structure, stage_validate
from review.failed_queue import send_to_failed_queue
from review.queue import send_to_review, load_resolved_review
from storage.assembler import assemble_final_json
from storage.output_writer import save_final_json, save_refined_recipe

logger = logging.getLogger(__name__)


def run_pipeline(file_path: str = "", raw_content=None, input_type: str = "") -> dict:
    ensure_data_dirs()
    max_retry = get_pipeline_option("max_llm_retry", 2)
    dish_id_for_error = "unknown"

    try:
        draft = stage_adapt(file_path=file_path, raw_content=raw_content, input_type=input_type)
    except Exception as e:
        path = send_to_failed_queue(dish_id_for_error, "adapt", e, {"file_path": file_path, "input_type": input_type})
        return {"status": "failed", "stage": "adapt", "failed_path": str(path)}

    try:
        recipe = stage_standardize(draft, max_retry)
        dish_id_for_error = recipe["dish_id"]
    except Exception as e:
        path = send_to_failed_queue(dish_id_for_error, "standardize", e, {"draft": asdict(draft)})
        return {"status": "failed", "stage": "standardize", "failed_path": str(path)}

    return _run_from_standardized(recipe)


def prepare_refined_recipe(file_path: str = "", raw_content=None, input_type: str = "") -> dict:
    """Run upload-time adaptation/standardization/refinement and persist its output.

    The later graph pipeline consumes this exact JSON, so refinement is not repeated.
    """
    ensure_data_dirs()
    max_retry = get_pipeline_option("max_llm_retry", 2)
    try:
        draft = stage_adapt(file_path=file_path, raw_content=raw_content, input_type=input_type)
        recipe = stage_standardize(draft, max_retry)
        refined = stage_refine(recipe)
        refined["_source_filename"] = Path(file_path).name if file_path else ""
        path = save_refined_recipe(refined)
        return {"status": "refined", "dish_id": refined["dish_id"], "refined_path": str(path)}
    except Exception as e:
        dish_id = locals().get("recipe", {}).get("dish_id", "unknown")
        path = send_to_failed_queue(dish_id, "refine_upload", e, {"file_path": file_path, "input_type": input_type})
        return {"status": "failed", "stage": "refine_upload", "failed_path": str(path)}


def run_from_refined(file_path: str) -> dict:
    """Continue from a previously saved refined recipe through graph structure/output."""
    ensure_data_dirs()
    try:
        recipe = json.loads(Path(file_path).read_text(encoding="utf-8"))
        if not isinstance(recipe, dict) or not recipe.get("dish_id") or not recipe.get("steps"):
            raise ValueError("refined recipe must contain dish_id and steps")
    except Exception as e:
        path = send_to_failed_queue("unknown", "refined_input", e, {"file_path": file_path})
        return {"status": "failed", "stage": "refined_input", "failed_path": str(path)}
    return _run_from_refined(recipe)


def _run_from_refined(recipe: dict) -> dict:
    dish_id = recipe["dish_id"]
    try:
        structured = stage_structure(recipe)
    except Exception as e:
        path = send_to_failed_queue(dish_id, "structure", e, {"recipe": recipe})
        return {"status": "failed", "stage": "structure", "failed_path": str(path)}
    return _validate_and_finalize(recipe, structured)


def _run_from_standardized(recipe: dict) -> dict:
    """从"标准化产物已就位"这一步开始跑完剩余阶段。拆成独立函数是为了让
    resume_from_review 可以直接复用（阶段6审核修复后不需要重新标准化/精细化）。"""
    dish_id = recipe["dish_id"]

    try:
        refined = stage_refine(recipe)
    except Exception as e:
        path = send_to_failed_queue(dish_id, "refine", e, {"recipe": recipe})
        return {"status": "failed", "stage": "refine", "failed_path": str(path)}

    try:
        structured = stage_structure(refined)
    except Exception as e:
        path = send_to_failed_queue(dish_id, "structure", e, {"recipe": refined})
        return {"status": "failed", "stage": "structure", "failed_path": str(path)}

    return _validate_and_finalize(refined, structured)


def _validate_and_finalize(recipe: dict, structured: dict) -> dict:
    dish_id = recipe["dish_id"]

    try:
        issues = stage_validate(structured)
    except Exception as e:
        path = send_to_failed_queue(dish_id, "validate", e, {"structured": structured})
        return {"status": "failed", "stage": "validate", "failed_path": str(path)}

    error_issues = [i for i in issues if i.severity == "error"]
    if error_issues:
        review_path = send_to_review(
            dish_id, recipe, structured, [i.to_dict() for i in issues]
        )
        logger.warning(f"菜谱[{dish_id}]存在{len(error_issues)}个待处理问题，已转入人工审核队列: {review_path}")
        return {
            "status": "pending_review", "dish_id": dish_id,
            "review_path": str(review_path), "issues": [i.to_dict() for i in issues],
        }

    final_json = assemble_final_json(recipe, structured)
    output_path = save_final_json(final_json)
    return {
        "status": "ok", "dish_id": dish_id, "output_path": str(output_path),
        "warnings": [i.to_dict() for i in issues],   # warning级issue不阻断，但保留在返回结果里供查看
    }


def resume_from_review(dish_id: str) -> dict:
    """人工把 review 文件的 status 改成 resolved 后，调用此函数继续走完阶段7。
    读取的是人工可能已经修改过的 structured 字段，而不是重新调用LLM。"""
    resolved = load_resolved_review(dish_id)
    if resolved is None:
        return {"status": "pending_review", "dish_id": dish_id, "message": "审核尚未完成（status非resolved）"}

    recipe = resolved["recipe"]
    structured = resolved["structured"]
    final_json = assemble_final_json(recipe, structured)
    output_path = save_final_json(final_json)
    return {"status": "ok", "dish_id": dish_id, "output_path": str(output_path)}
