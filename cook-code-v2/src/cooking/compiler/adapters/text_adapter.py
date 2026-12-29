"""
纯文本 / Markdown 输入适配器。不做结构化解析，只提取文件名作为 hint_name，
正文原样传递给阶段2的 LLM 去理解——纯文本菜谱格式千差万别，规则解析投入产出比低。
"""
from pathlib import Path

from cooking.compiler.adapters.base import RecipeDraft


def adapt_text(raw_text: str, source_ref: str = "") -> RecipeDraft:
    hint_name = ""
    if source_ref:
        hint_name = Path(source_ref).stem

    source_type = "markdown" if raw_text.strip().startswith("#") else "text"

    return RecipeDraft(
        source_type=source_type,
        raw_text=raw_text.strip(),
        hint_name=hint_name,
        source_ref=source_ref,
    )


def adapt_text_file(file_path: str) -> RecipeDraft:
    text = Path(file_path).read_text(encoding="utf-8")
    return adapt_text(text, source_ref=file_path)
