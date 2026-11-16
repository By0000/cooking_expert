"""调味品用量精细化任务，对齐黄江勇项目 ingredient_task.py。"""
from refine.base_task import RefineTask


class IngredientAmountRefineTask(RefineTask):
    task_name = "ingredient_amount"

    def create_prompt(self, recipe: dict, step: str) -> str:
        return f"""\
以下为一道菜谱的具体内容：
{recipe}

请根据以上信息，推理烹饪步骤："{step}"
中调味品所需要的具体数量（克/毫升等，给出数字）。
思考路径：烹饪时间 -> 食材物理特性 -> 食材形状 -> 最终数量。

请直接输出精细化后的完整步骤文本（包含具体数量），不要输出解释。
"""
