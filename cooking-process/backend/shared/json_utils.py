"""
后端公共 JSON 解析工具

从 LLM 响应文本中安全地提取并解析 JSON。
"""

import json
import re
from typing import Any, Optional


def extract_json(text: str) -> Optional[str]:
    """从文本中提取第一个完整的 JSON 对象字符串"""
    match = re.search(r'\{.*\}', text, re.DOTALL)
    return match.group(0) if match else None


def safe_json_parse(text: str, default: Any = None) -> Any:
    """安全地从字符串中解析 JSON，失败时返回 default"""
    try:
        json_text = extract_json(text.strip())
        if json_text:
            return json.loads(json_text)
        return json.loads(text.strip())
    except (json.JSONDecodeError, AttributeError, TypeError):
        return default
