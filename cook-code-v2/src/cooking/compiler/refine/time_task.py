"""时间精细化任务，对齐黄江勇项目 time_task.py。"""
from cooking.compiler.refine.base_task import RefineTask
from cooking.compiler.prompt_loader import load_prompt


class TimeRefineTask(RefineTask):
    task_name = "time"

    def create_prompt(self, recipe: dict, step: str) -> str:
        return load_prompt("refine.time.user.md").replace("{recipe}", str(recipe)).replace("{step}", step)
