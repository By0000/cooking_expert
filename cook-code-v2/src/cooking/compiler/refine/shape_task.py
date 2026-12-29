"""形状精细化任务，shape_list 固定为 config.constants.SHAPE_LIST（用户决策：阶段3固定枚举）。"""
from cooking.compiler.constants import SHAPE_LIST
from cooking.compiler.refine.base_task import RefineTask
from cooking.compiler.prompt_loader import load_prompt


class ShapeRefineTask(RefineTask):
    task_name = "shape"

    def create_prompt(self, recipe: dict, step: str) -> str:
        return load_prompt("refine.shape.user.md").replace("{recipe}", str(recipe)).replace("{step}", step).replace("{SHAPE_LIST}", str(SHAPE_LIST))
