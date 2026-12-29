"""Shared display metadata. Never serialize this catalogue into asset payloads."""
from dataclasses import dataclass
import re


@dataclass(frozen=True)
class Device:
    device_id: str
    display_name: str
    adapter: str
    legacy_aliases: tuple[str, ...]


DEVICES = (
    Device("openfire_household", "家庭明火炒菜机", "openfire",
           ("OpenFire Household", "OpenFire", "家庭明火", "家庭炒菜机", "明火")),
    Device("btbu_robot", "BTBU机械臂", "btbu",
           ("BTBU Robot Arm", "BTBU Robot", "BTBU", "BTBU机器人", "BTBU 机器人", "BTBU炒菜机器人",
            "北工商炒菜机器人", "北工商机械臂", "北工商", "机械臂", "炒菜机器人")),
    Device("midea_steam_roast", "美的微蒸烤一体机", "midea",
           ("Midea Steam Roast", "Midea", "Midea 蒸烤箱", "美的蒸烤箱", "美的蒸烤一体机",
            "美的微蒸烤", "美的蒸烤设备", "美的")),
)
BY_ID = {d.device_id: d for d in DEVICES}


def _key(value):
    return " ".join(value.split()).casefold()


_INDEX = {}
for device in DEVICES:
    for token in (device.device_id, device.display_name, device.adapter, *device.legacy_aliases):
        if _INDEX.setdefault(_key(token), device.device_id) != device.device_id:
            raise ValueError(f"设备别名冲突 {token}")


def resolve_device(value):
    """Exact match for historical names at import/search boundaries."""
    return _INDEX.get(_key(value)) if isinstance(value, str) else None


def import_device(value):
    """Decode legacy protocol types only at the file import boundary."""
    if value == "robot":
        return "btbu_robot"
    if value == "steam_roast":
        return "midea_steam_roast"
    return resolve_device(value)


def mentioned_device(text):
    """Match names in requests without consuming a prefix of another identifier."""
    for d in DEVICES:
        for name in (d.device_id, d.display_name, *d.legacy_aliases):
            if re.search(r"(?<![a-z0-9_-])" + re.escape(name) + r"(?![a-z0-9_-])", text, re.I):
                return d.device_id
    return None


def display_name(device_id):
    device = BY_ID.get(device_id)
    return device.display_name if device else f"未知设备（{device_id or '未记录'}）"


def catalogue():
    return {d.device_id: dict(device_id=d.device_id, name=d.display_name,
            display_name=d.display_name, adapter=d.adapter, execution="adapter_available",
            requires_recipe_validation=True, dispatch_available=False, adapter_available=True)
            for d in DEVICES}


def device_response(q=""):
    devices = catalogue()
    if q.strip():
        matched = resolve_device(q)
        devices = {k: v for k, v in devices.items() if k == matched or q.strip() in v["display_name"]}
    return {"devices": devices, "dispatch_available": False}
