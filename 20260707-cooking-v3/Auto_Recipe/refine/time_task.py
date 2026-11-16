"""时间精细化任务，对齐黄江勇项目 time_task.py。"""
from refine.base_task import RefineTask


class TimeRefineTask(RefineTask):
    task_name = "time"

    def create_prompt(self, recipe: dict, step: str) -> str:
        return f"""\
以下为一道菜谱的具体内容：
{recipe}

请根据以上信息，推理烹饪步骤："{step}"
所需要的具体烹饪时间（秒或分钟，选择更符合该操作量级的单位）。
思考路径：烹饪温度 -> 烹饪方法 -> 食材形状 -> 最终时间。

请直接输出精细化后的完整步骤文本（包含具体时长），不要输出解释。
"""
