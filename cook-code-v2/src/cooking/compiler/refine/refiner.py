"""
阶段3 编排入口：逐步骤分类 -> 按优先级选任务精细化 -> 替换步骤文本。
输出结构不变（仍是 {..., "steps": [str]}），只是 steps 内容更精确。
"""
import logging

from cooking.compiler.refine.classifier import classify_step
from cooking.compiler.refine.task_registry import get_task_instance

logger = logging.getLogger(__name__)


def refine_recipe(recipe: dict, max_retry: int = 2) -> dict:
    refined_steps = []
    step_reports = []  # 记录每步的分类和是否被改写，写入中间产物供调试/审核使用

    for idx, step in enumerate(recipe.get("steps", [])):
        classification = classify_step(recipe, step, max_retry=max_retry)
        new_step = step
        applied_task = None

        if classification.get("need_processing"):
            task = get_task_instance(classification.get("task_category", []))
            if task:
                applied_task = task.task_name
                new_step = task.predict(recipe, step)

        refined_steps.append(new_step)
        step_reports.append({
            "index": idx,
            "original": step,
            "refined": new_step,
            "task_category": classification.get("task_category", []),
            "applied_task": applied_task,
        })

    result = dict(recipe)
    result["steps"] = refined_steps
    result["_refine_report"] = step_reports  # 前缀下划线标记为中间调试字段，最终输出组装时会被剔除
    return result
