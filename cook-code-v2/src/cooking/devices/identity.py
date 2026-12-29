"""Stable identifiers for BTBU process files, independent of revision."""
from cook_data_core.devices import display_name
import json

from cooking.core.paths import project_root

DYNAMIC_START = 54
DYNAMIC_END = 999


def validate_config(config, scope):
    first = ["dish_宫保鸡丁", "dish_青椒炒肉丝", "dish_酸辣土豆丝"]
    ordered = first + [rid for rid in scope if rid not in first]
    expected = {rid: f"{i:03d}" for i, rid in enumerate(ordered, 1)}
    if len(expected) != 53 or set(scope) != set(expected) or config["dishes"] != expected:
        raise ValueError("invalid 53-dish identifier mapping")
    if config["scheme"] != "88.528.909/chufang" or config["devices"]["btbu_robot"] != {
        "device_type": "001", "process_info_type": "002"
    }:
        raise ValueError(display_name("btbu_robot") + " 标识方案无效")


def identity_tag(recipe_id: str, device_id: str = "btbu_robot", *, repository=None) -> str:
    root = project_root() / "config"
    try:
        config = json.loads((root / "identity_tags.json").read_text("utf8"))
        validate_config(config, json.loads((root / "scope_53.json").read_text("utf8")))
        if device_id != "btbu_robot":
            raise ValueError("unsupported device")
        device = config["devices"][device_id]
        if recipe_id in config['dishes']:
            code = config['dishes'][recipe_id]
        elif repository is None:
            raise ValueError('菜谱未分配编号，需提供有效主菜谱仓库')
        else:
            code = repository.ensure_identity_code(recipe_id)
            if not (isinstance(code, str) and len(code) == 3 and code.isascii() and code.isdigit()
                    and DYNAMIC_START <= int(code) <= DYNAMIC_END):
                raise ValueError('动态标识编号不合法')
        return ".".join((config["scheme"], device["device_type"],
                         device["process_info_type"], code))
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise ValueError(f"标识配置错误 {recipe_id} / {device_id}: {exc}") from exc
