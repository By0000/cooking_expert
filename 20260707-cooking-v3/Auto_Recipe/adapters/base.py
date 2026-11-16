"""
阶段1 输入适配层的统一输出格式。

无论输入是纯文本、Markdown 还是结构化 JSON，adapter 都只负责"归一化格式"，
不做任何语义理解（不用LLM）——语义理解留给阶段2 standardize 用LLM兜底。

这个 Draft 结构是流水线的第一个契约点：以后新增 PDF/OCR/网页 adapter，
只需要保证输出符合这个字段集合，pipeline 后续阶段完全不用改。
"""
from dataclasses import dataclass, field


@dataclass
class RecipeDraft:
    source_type: str            # "text" | "markdown" | "structured_json" | 未来可扩展 "pdf" | "image" | "url"
    raw_text: str                # 未结构化的原始文本，交给阶段2的LLM解析
    hint_name: str = ""          # 从文件名/标题等线索猜测的菜名，供LLM标准化时参考
    hint_ingredients: list = field(default_factory=list)   # 若输入已有明确食材列表，直接传递，减少LLM推理负担
    hint_steps: list = field(default_factory=list)         # 若输入已有明确步骤列表，直接传递
    source_ref: str = ""         # 原始文件路径或来源标识，便于追溯
