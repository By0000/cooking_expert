"""
JSON 解析与重试封装。extract_json/safe_json_parse 直接对齐黄江勇项目
utils/json_utils.py 的实现；call_llm_json 在此基础上加了重试和统一的失败信号。

设计要点：重试耗尽后不返回降级的空结构（那样会静默污染下游），而是抛出
LLMJsonError，由 pipeline 捕获并把整个菜谱转入人工处理队列（阶段6/失败队列）。
"""
import json
import re
from typing import Any, Optional

from cooking.llm.gateway import call_llm


class LLMJsonError(Exception):
    """LLM 调用重试耗尽后仍未能解析出合法 JSON。"""

    def __init__(self, task: str, last_raw_response: str):
        self.task = task
        self.last_raw_response = last_raw_response
        super().__init__(f"LLM任务[{task}]重试耗尽仍未解析出合法JSON")


def extract_json(text: str) -> Optional[str]:
    """优先匹配最外层 {...} 或 [...]，兼容模型偶尔输出的 ```json 代码块包裹。

    注意：必须先看文本实际以哪种括号开头再选正则，否则当整体是数组但数组元素是
    对象时（如 "[{...}]"），\\{.*\\} 会抢先匹配到数组内部的对象，把外层[]丢掉。
    """
    stripped = text.strip()
    stripped = re.sub(r"^```(?:json)?\s*|\s*```$", "", stripped.strip(), flags=re.MULTILINE)

    brace_pos = stripped.find("{")
    bracket_pos = stripped.find("[")
    if bracket_pos != -1 and (brace_pos == -1 or bracket_pos < brace_pos):
        patterns = (r"\[.*\]", r"\{.*\}")
    else:
        patterns = (r"\{.*\}", r"\[.*\]")

    for pattern in patterns:
        match = re.search(pattern, stripped, re.DOTALL)
        if match:
            return match.group(0)
    return None


def safe_json_parse(text: str, default: Any = None) -> Any:
    try:
        json_text = extract_json(text)
        return json.loads(json_text) if json_text else json.loads(text.strip())
    except (json.JSONDecodeError, AttributeError, TypeError):
        return default


def call_llm_json(task: str, system: str, user_prompt: str, max_retry: int = 2) -> Any:
    """调用 LLM 并解析 JSON，解析失败时重试；每次重试都在 prompt 里追加更强的格式要求。"""
    last_raw = ""
    for attempt in range(max_retry + 1):
        prompt = user_prompt
        if attempt > 0:
            prompt = (
                user_prompt
                + f"\n\n【重试提示，第{attempt}次】你上一次的输出不是合法JSON，"
                  "请严格只输出JSON本身，不要添加解释文字或代码块标记。"
            )
        last_raw = call_llm(task, system, prompt)
        parsed = safe_json_parse(last_raw, default=None)
        if parsed is not None:
            return parsed
    raise LLMJsonError(task, last_raw)

