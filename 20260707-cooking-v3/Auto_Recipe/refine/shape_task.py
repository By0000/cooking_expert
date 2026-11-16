"""形状精细化任务，shape_list 固定为 config.constants.SHAPE_LIST（用户决策：阶段3固定枚举）。"""
from config.constants import SHAPE_LIST
from refine.base_task import RefineTask


class ShapeRefineTask(RefineTask):
    task_name = "shape"

    def create_prompt(self, recipe: dict, step: str) -> str:
        return f"""\
以下为一道菜谱的具体内容：
{recipe}

请根据以上信息，判断烹饪步骤："{step}"
中食材需要被处理成的形状，必须从以下列表中选择一种：{SHAPE_LIST}
思考路径：食材物理特性 -> 在菜肴中的用途 -> 与其他食材的协调性 -> 烹饪方法 -> 最终形状。

请输出精细化后的完整步骤文本（包含选定的形状描述），不要输出解释。
"""
