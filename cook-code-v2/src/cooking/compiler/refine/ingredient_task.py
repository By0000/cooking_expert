"""调味品用量精细化任务，对齐黄江勇项目 ingredient_task.py。"""
from cooking.compiler.refine.base_task import RefineTask
from cooking.compiler.prompt_loader import load_prompt


class IngredientAmountRefineTask(RefineTask):
    task_name = "ingredient_amount"

    def create_prompt(self, recipe: dict, step: str) -> str:
        return load_prompt("refine.ingredient_amount.user.md").replace("{recipe}", str(recipe)).replace("{step}", step)
