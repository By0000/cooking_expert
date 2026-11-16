import json
from pathlib import Path
from typing import Any, Dict, Iterable


def load_json(path: str | Path) -> Dict[str, Any]:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def _format_list_one_per_line(value: list[Any], indent_level: int) -> str:
    prefix = "  " * indent_level
    item_prefix = "  " * (indent_level + 1)
    items = [json.dumps(item, ensure_ascii=False, separators=(",", ":")) for item in value]
    body = ",\n".join(f"{item_prefix}{item}" for item in items)
    return "[\n" + body + "\n" + prefix + "]"


def _dump_with_inline_fields(obj: Dict[str, Any], inline_fields: set[str]) -> str:
    lines: list[str] = ["{"]
    keys = list(obj.keys())
    for idx, key in enumerate(keys):
        value = obj[key]
        is_inline = key in inline_fields
        if is_inline:
            if isinstance(value, list):
                value_str = _format_list_one_per_line(value, indent_level=1)
            else:
                value_str = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
        else:
            value_str = json.dumps(value, ensure_ascii=False, indent=2)
            value_str = value_str.replace("\n", "\n  ")
        comma = "," if idx < len(keys) - 1 else ""
        lines.append(f'  "{key}": {value_str}{comma}')
    lines.append("}")
    return "\n".join(lines)


def save_json(
    obj: Dict[str, Any],
    path: str | Path,
    inline_fields: Iterable[str] | None = None,
) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    inline_set = set(inline_fields or [])
    with path.open("w", encoding="utf-8") as f:
        if inline_set and isinstance(obj, dict):
            f.write(_dump_with_inline_fields(obj, inline_set))
        else:
            json.dump(obj, f, ensure_ascii=False, indent=2)
