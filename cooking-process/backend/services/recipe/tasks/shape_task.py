from typing import Any, Dict, List
from .base_task import PredictionTask


class ShapePredictionTask(PredictionTask):
    """形状预测任务"""

    def __init__(self, model: Any, shape_list: List[str]):
        super().__init__(model)
        self.shape_list = shape_list

    def create_prompt(self, recipe: Dict[str, Any], step: str) -> str:
        # 构建提示词
        return f"""
        你是一位有多年烹饪经验的烹饪大师，熟知各种烹饪相关知识。 
        以下为一道菜谱的具体内容：
        {recipe}
        
        请根据以上所给的知识回答烹饪步骤："{step}"
        中需要将食材精细化处理的形状，你应该从shape_list中选择一种，shape_list={self.shape_list}。
        你需要从以下思维方式进行思考：
        物理特性->在菜肴中的用途->与其他材料的协调性->烹饪方法->最终的形状。

        请记住，你应该输出精细化处理好后的步骤，应该包含预测的形状。
        不要添加任何解释或说明，直接返回修改后的烹饪步骤。
        """ 