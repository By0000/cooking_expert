import json
import re
from typing import Any, Dict, Optional


def extract_json(text: str) -> Optional[str]:
    """从文本中提取JSON字符串"""
    json_pattern = r'\{.*\}'
    json_match = re.search(json_pattern, text, re.DOTALL)
    if json_match:
        return json_match.group(0)
    return None


def safe_json_parse(text: str, default: Any = None) -> Any:
    """安全地解析JSON字符串，失败时返回默认值"""
    try:
        # 先尝试提取JSON部分
        json_text = extract_json(text.strip())
        if json_text:
            return json.loads(json_text)
        else:
            # 如果没有找到JSON，直接尝试解析
            return json.loads(text.strip())
    except (json.JSONDecodeError, AttributeError, TypeError) as e:
        print(f"JSON解析失败: {e}")
        return default 