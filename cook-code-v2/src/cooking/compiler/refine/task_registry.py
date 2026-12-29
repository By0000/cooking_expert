'Refinement task registry.'
from typing import Optional

from cooking.compiler.constants import TASK_PRIORITY
from cooking.compiler.refine.base_task import RefineTask
from cooking.compiler.refine.shape_task import ShapeRefineTask
from cooking.compiler.refine.temperature_task import TemperatureRefineTask
from cooking.compiler.refine.time_task import TimeRefineTask
from cooking.compiler.refine.ingredient_task import IngredientAmountRefineTask

_TASK_MAPPING = {
    "shape": ShapeRefineTask,
    "temperature": TemperatureRefineTask,
    "time": TimeRefineTask,
    "ingredient_amount": IngredientAmountRefineTask,
}


def get_task_instance(task_categories: list[str]) -> Optional[RefineTask]:
    """按 TASK_PRIORITY 顺序，取命中的分类里优先级最高的一个任务实例。"""
    for task_type in TASK_PRIORITY:
        if task_type in task_categories:
            task_class = _TASK_MAPPING.get(task_type)
            if task_class:
                return task_class()
    return None
