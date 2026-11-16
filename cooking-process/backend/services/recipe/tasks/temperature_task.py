from typing import Any, Dict
import re
from .base_task import PredictionTask


class TemperaturePredictionTask(PredictionTask):
    """温度预测任务"""

    def __init__(self, model: Any):
        super().__init__(model)

    def create_prompt(self, recipe: Dict[str, Any], step: str) -> str:
        return f"""
        你是一位有多年烹饪经验的烹饪大师，熟知各种烹饪相关知识。
        以下为一道菜谱的具体内容：
        {recipe}

        请根据以上所给的知识回答烹饪步骤："{step}"
        推理出烹饪需要的温度（摄氏度）。
        你需要从以下思维方式进行思考：
        烹饪时间->烹饪方法->食材形状->最终的温度。

        请记住，你应该输出精细化处理好后的步骤，应该包含烹饪的温度。
        温度必须是一个具体的单一整数值，例如180°C，不要输出温度范围（如160-180°C）。
        示例输出："热锅下油，在180°C下放入蒜末爆香"
        不要添加任何解释或说明，直接返回修改后的烹饪步骤。
        """

    def extract_prediction(self, response: str) -> str:
        """从模型响应中提取预测结果，将温度范围替换为中间值"""
        result = response.strip()
        # 匹配温度范围模式，如 160-180°C、160—180℃、160~180度
        range_pattern = r'(\d{2,3})\s*[-—~～]\s*(\d{2,3})\s*([°℃度])'
        match = re.search(range_pattern, result)
        if match:
            low = int(match.group(1))
            high = int(match.group(2))
            unit = match.group(3)
            midpoint = (low + high) // 2
            result = re.sub(range_pattern, f'{midpoint}{unit}', result, count=1)
        return result