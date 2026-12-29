"""温度精细化任务，对齐黄江勇项目 temperature_task.py，含温度范围压中点值的后处理。"""
import re

from cooking.compiler.refine.base_task import RefineTask
from cooking.compiler.prompt_loader import load_prompt

_RANGE_PATTERN = r"(\d{2,3})\s*[-—~～]\s*(\d{2,3})\s*([°℃度])"


class TemperatureRefineTask(RefineTask):
    task_name = "temperature"

    def create_prompt(self, recipe: dict, step: str) -> str:
        return load_prompt("refine.temperature.user.md").replace("{recipe}", str(recipe)).replace("{step}", step)

    def extract_prediction(self, response: str) -> str:
        result = response.strip()
        match = re.search(_RANGE_PATTERN, result)
        if match:
            low, high, unit = int(match.group(1)), int(match.group(2)), match.group(3)
            result = re.sub(_RANGE_PATTERN, f"{(low + high) // 2}{unit}", result, count=1)
        return result
