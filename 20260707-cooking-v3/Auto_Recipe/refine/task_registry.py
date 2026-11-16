"""
精细化任务注册表。对齐黄江勇项目 tasks/task_registry.py 的按优先级选任务逻辑。

【可升级点】新增任务类型时：
  1. 新增一个 xxx_task.py，继承 RefineTask
  2. 在 _TASK_MAPPING 里注册
  3. 在 config/constants.py 的 TASK_PRIORITY 里插入优先级位置
  4. 同步更新 refine/classifier.py 的判断标准表
"""
from typing import Optional

from config.constants import TASK_PRIORITY
from refine.base_task import RefineTask
from refine.shape_task import ShapeRefineTask
from refine.temperature_task import TemperatureRefineTask
from refine.time_task import TimeRefineTask
from refine.ingredient_task import IngredientAmountRefineTask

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
