"""阶段4a：L1标签抽取。固定维度，防止LLM发散（用户决策）。"""
from cooking.compiler.prompt_loader import load_prompt
from cooking.compiler.constants import TAG_DIMENSIONS
from cooking.compiler.json_utils import call_llm_json, LLMJsonError

TAGS_SYSTEM = load_prompt("structure.tags.system.md")

TAGS_PROMPT_TEMPLATE = load_prompt("structure.tags.user.md")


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
