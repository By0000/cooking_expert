"""
阶段3 步骤分类器。直接对齐黄江勇项目 core/task_classifier.py 的判断标准表和
输出格式，只是改成走本项目统一的 call_llm_json 封装（带重试）。
"""
from llm.json_utils import call_llm_json, LLMJsonError

CLASSIFY_SYSTEM = "你是一位专业菜谱分析员，只输出JSON，不输出任何解释文字。"

CLASSIFY_PROMPT_TEMPLATE = """\
## 角色定义
你需要精准识别烹饪步骤的任务类别并判断是否需要进行精细化处理。

## 输入数据
待分析菜谱：{recipe_name}（食材：{ingredients}）
待判断步骤：{step}

## 判断标准表
| 任务类别符号 | 任务类别 | 需要处理的依据 |
|---|---|---|
| shape | 食材形状预处理 | 涉及刀工处理（切、剁等）但没有给出具体形状（块状/丝状等） |
| temperature | 烹饪温度 | 涉及加热烹饪但温度模糊（如"大火""文火"），没有具体摄氏度 |
| time | 烹饪时间 | 涉及定时操作但时间模糊（如"一会儿"），没有具体时长 |
| ingredient_amount | 调味品数量 | 涉及调味品但用量模糊（如"适量""少许"） |
| other | 其它 | 不在以上类别中，不需要处理 |

## 输出JSON格式
{{"step": "步骤内容", "task_category": ["分类1", "分类2", ...], "need_processing": true或false}}

严格只输出JSON本身，不要添加解释、不要使用代码块标记。
"""


def classify_step(recipe: dict, step: str, max_retry: int = 2) -> dict:
    ingredient_names = "、".join(i["name"] for i in recipe.get("ingredients", []))
    prompt = CLASSIFY_PROMPT_TEMPLATE.format(
        recipe_name=recipe.get("name", ""), ingredients=ingredient_names, step=step
    )
    default = {"step": step, "task_category": ["other"], "need_processing": False}
    try:
        result = call_llm_json("classify", CLASSIFY_SYSTEM, prompt, max_retry=max_retry)
    except LLMJsonError:
        # 分类失败不阻断整条流水线：退化为"不需要处理"，原步骤原样保留
        return default
    if not isinstance(result, dict) or "task_category" not in result:
        return default
    return result
