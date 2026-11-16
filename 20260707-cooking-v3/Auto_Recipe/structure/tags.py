"""阶段4a：L1标签抽取。固定维度，防止LLM发散（用户决策）。"""
from config.constants import TAG_DIMENSIONS
from llm.json_utils import call_llm_json, LLMJsonError

TAGS_SYSTEM = "你是一位专业菜谱分析员，只输出JSON数组，不输出任何解释文字。"

TAGS_PROMPT_TEMPLATE = """\
以下是一份完整菜谱：
菜名：{name}
食材：{ingredients}
步骤：
{steps}

请从以下固定维度中给这道菜打标签，每个维度输出0~2个最贴切的取值：
维度列表：{dimensions}

输出JSON数组，格式：
[{{"dimension": "菜系", "value": "川菜"}}, {{"dimension": "口味", "value": "香辣"}}, ...]

要求：
1. dimension 必须是给定维度列表中的值，不要自创新维度。
2. 如果某个维度无法判断，直接跳过该维度，不要输出空value。
3. 严格只输出JSON数组本身，不要添加解释、不要使用代码块标记。
"""


def extract_tags(recipe: dict, max_retry: int = 2) -> list[dict]:
    ingredient_names = "、".join(i["name"] for i in recipe.get("ingredients", []))
    steps_text = "\n".join(f"{i + 1}. {s}" for i, s in enumerate(recipe.get("steps", [])))
    prompt = TAGS_PROMPT_TEMPLATE.format(
        name=recipe.get("name", ""), ingredients=ingredient_names,
        steps=steps_text, dimensions="/".join(TAG_DIMENSIONS),
    )
    try:
        result = call_llm_json("structure", TAGS_SYSTEM, prompt, max_retry=max_retry)
    except LLMJsonError:
        return []
    if not isinstance(result, list):
        return []
    return [t for t in result if isinstance(t, dict) and t.get("dimension") in TAG_DIMENSIONS and t.get("value")]
