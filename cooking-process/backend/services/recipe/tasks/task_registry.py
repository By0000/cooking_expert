from typing import Dict, Type, Any, List
from .base_task import PredictionTask
from .shape_task import ShapePredictionTask
from .temperature_task import TemperaturePredictionTask
from .time_task import TimePredictionTask
from .ingredient_task import IngredientAmountPredictionTask


class TaskRegistry:
    """任务注册器，管理任务类型与类的映射关系"""
    
    def __init__(self):
        # 定义任务类型与类的映射关系
        self._task_mapping: Dict[str, Type[PredictionTask]] = {
            "shape": ShapePredictionTask,
            "temperature": TemperaturePredictionTask,
            "time": TimePredictionTask,
            "ingredient_amount": IngredientAmountPredictionTask,
        }
        # 任务优先级：shape > temperature > time > ingredient_amount
        self._priority_order = ["shape", "temperature", "time", "ingredient_amount"]
    
    def register_task(self, task_type: str, task_class: Type[PredictionTask]) -> None:
        """注册新的任务类型"""
        self._task_mapping[task_type] = task_class
    
    def get_task_class(self, task_type: str) -> Type[PredictionTask]:
        """获取任务类"""
        return self._task_mapping.get(task_type)
    
    def get_task_instance(self, task_categories: List[str], model: Any, **kwargs) -> PredictionTask:
        """根据任务类型列表获取对应的任务实例（按优先级）"""
        for task_type in self._priority_order:
            if task_type in task_categories:
                task_class = self.get_task_class(task_type)
                if task_class:
                    # 特殊处理形状任务需要额外参数
                    if task_type == "shape" and "shape_list" in kwargs:
                        return task_class(model, kwargs["shape_list"])
                    else:
                        return task_class(model)
        return None
    
    def get_supported_tasks(self) -> List[str]:
        """获取支持的任务类型列表"""
        return list(self._task_mapping.keys())
    
    def get_priority_order(self) -> List[str]:
        """获取任务优先级顺序"""
        return self._priority_order.copy() 