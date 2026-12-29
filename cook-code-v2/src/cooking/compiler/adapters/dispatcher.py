'Input adapter dispatch.'
from pathlib import Path

from cooking.compiler.adapters.base import RecipeDraft
from cooking.compiler.adapters.text_adapter import adapt_text, adapt_text_file
from cooking.compiler.adapters.structured_json_adapter import adapt_structured_json, adapt_structured_json_file

_EXT_ROUTES = {
    ".json": adapt_structured_json_file,
    ".txt": adapt_text_file,
    ".md": adapt_text_file,
}


def dispatch_file(file_path: str, input_type: str = "") -> RecipeDraft:
    """input_type 显式指定时优先生效，否则按文件后缀自动路由。"""
    if input_type == "structured_json":
        return adapt_structured_json_file(file_path)
    if input_type in ("text", "markdown"):
        return adapt_text_file(file_path)

    ext = Path(file_path).suffix.lower()
    adapter_fn = _EXT_ROUTES.get(ext)
    if not adapter_fn:
        raise ValueError(f"不支持的输入文件类型: {ext}，请显式传入 input_type 或新增对应 adapter")
    return adapter_fn(file_path)


def dispatch_raw(content: str | dict, input_type: str, source_ref: str = "") -> RecipeDraft:
    """直接传入内存中的内容（字符串或dict），跳过文件读取，供未来 Agent/API 场景直接调用。"""
    if input_type == "structured_json":
        data = content if isinstance(content, dict) else __import__("json").loads(content)
        return adapt_structured_json(data, source_ref=source_ref)
    if input_type in ("text", "markdown"):
        return adapt_text(content, source_ref=source_ref)
    raise ValueError(f"不支持的 input_type: {input_type}")
