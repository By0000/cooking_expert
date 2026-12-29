from __future__ import annotations
import re

PREHEAT_KEYWORDS = ("预热", "加热至", "烤箱预热", "设备预热")

COOK_KEYWORDS = ("蒸", "烤", "烹饪", "加热", "焖", "煮", "炖", "烘")

OPERATOR_KEYWORDS = ("取出", "放入", "打开", "关闭", "检查", "翻面", "搅拌", "装盘", "盛出")

MODE_KEYWORDS = {
    "steam_roast": ("蒸烤", "先蒸后烤"),
    "steam": ("蒸汽", "清蒸", "蒸"),
    "roast": ("烤", "烘烤", "烘焙"),
    "grill": ("烧烤", "炙烤"),
}

def _temperature(text: str) -> int | None:
    match = re.search(r"(\d+)\s*(?:℃|°\s*C|度|摄氏度)", text, re.IGNORECASE)
    return int(match.group(1)) if match else None

def _duration(text: str) -> int | None:
    total = 0
    for match in re.finditer(r"(\d+(?:\.\d+)?)\s*(分钟|分|min(?:ute)?s?)", text, re.IGNORECASE):
        total += int(float(match.group(1)) * 60)
    for match in re.finditer(r"(\d+(?:\.\d+)?)\s*(秒|s(?:ec(?:ond)?s?)?)\b", text, re.IGNORECASE):
        total += int(float(match.group(1)))
    return total or None

def _mode(text: str) -> str | None:
    return next((mode for mode, words in MODE_KEYWORDS.items() if any(word in text for word in words)), None)
