from typing import Any, Dict
from .base_task import PredictionTask


class IngredientAmountPredictionTask(PredictionTask):
    """调味品数量预测任务"""

    def __init__(self, model: Any):
        super().__init__(model)

    def create_prompt(self, recipe: Dict[str, Any], step: str) -> str:
        return f"""
        你是一位有多年烹饪经验的烹饪大师，熟知各种烹饪相关知识。
        以下为一道菜谱的具体内容：
        {recipe}

        请根据以上所给的知识回答烹饪步骤："{step}"
        推理出烹饪需要的调味品数量（克）。
        你需要从以下思维方式进行思考：
        烹饪时间->食材物理特性->食材形状->最终的数量。 

        请记住，你应该输出精细化处理好后的步骤，应该包含调味品的数量。
        不要添加任何解释或说明，直接返回修改后的烹饪步骤。
        """ 