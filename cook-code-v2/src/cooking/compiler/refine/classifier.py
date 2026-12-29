"""
阶段3 步骤分类器。直接对齐黄江勇项目 core/task_classifier.py 的判断标准表和
输出格式，只是改成走本项目统一的 call_llm_json 封装（带重试）。
"""
from cooking.compiler.prompt_loader import load_prompt
from cooking.compiler.json_utils import call_llm_json, LLMJsonError

CLASSIFY_SYSTEM = load_prompt("refine.classify.system.md")

CLASSIFY_PROMPT_TEMPLATE = load_prompt("refine.classify.user.md")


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
