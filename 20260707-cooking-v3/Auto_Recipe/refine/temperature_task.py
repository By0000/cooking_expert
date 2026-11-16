"""温度精细化任务，对齐黄江勇项目 temperature_task.py，含温度范围压中点值的后处理。"""
import re

from refine.base_task import RefineTask

_RANGE_PATTERN = r"(\d{2,3})\s*[-—~～]\s*(\d{2,3})\s*([°℃度])"


class TemperatureRefineTask(RefineTask):
    task_name = "temperature"

    def create_prompt(self, recipe: dict, step: str) -> str:
        return f"""\
以下为一道菜谱的具体内容：
{recipe}

请根据以上信息，推理烹饪步骤："{step}"
所需要的具体烹饪温度（摄氏度）。
思考路径：烹饪时间 -> 烹饪方法 -> 食材形状 -> 最终温度。

温度必须是一个具体的单一整数值，例如180°C，不要输出温度范围（如160-180°C）。
示例输出："热锅下油，在180°C下放入蒜末爆香"
请直接输出精细化后的完整步骤文本，不要输出解释。
"""

    def extract_prediction(self, response: str) -> str:
        result = response.strip()
        match = re.search(_RANGE_PATTERN, result)
        if match:
            low, high, unit = int(match.group(1)), int(match.group(2)), match.group(3)
            result = re.sub(_RANGE_PATTERN, f"{(low + high) // 2}{unit}", result, count=1)
        return result
