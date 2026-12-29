from cooking.compiler.constants import STATE_CATEGORIES
from cooking.compiler.prompt_loader import load_prompt


STANDARDIZE_SYSTEM = load_prompt("standardize.system.md")
STANDARDIZE_USER_TEMPLATE = load_prompt("standardize.user.md")


def build_standardize_prompt(raw_text: str, hint_name: str, hint_ingredients: list, hint_steps: list) -> str:
    return STANDARDIZE_USER_TEMPLATE.format(
        raw_text=raw_text,
        hint_name=hint_name or "（无）",
        hint_ingredients=hint_ingredients or "（无）",
        hint_steps=hint_steps or "（无）",
        categories="/".join(STATE_CATEGORIES),
    )
