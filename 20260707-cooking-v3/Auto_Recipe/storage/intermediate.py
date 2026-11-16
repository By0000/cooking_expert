"""
中间产物落盘（用户决策：保留中间产物，方便调试和重跑）。

每个菜谱一个子目录：data/intermediate/{dish_id}/，每个阶段一个文件：
  01_draft.json / 02_standardized.json / 03_refined.json / 04_structured.json
调试或重跑某一阶段时，可以直接读取上一阶段的落盘文件作为输入，不用从头跑。
"""
import json
from dataclasses import asdict, is_dataclass
from pathlib import Path

from config.settings import INTERMEDIATE_DIR

_STAGE_FILENAMES = {
    "draft": "01_draft.json",
    "standardized": "02_standardized.json",
    "refined": "03_refined.json",
    "structured": "04_structured.json",
}


def _to_jsonable(obj):
    if is_dataclass(obj):
        return asdict(obj)
    return obj


def save_stage(dish_id: str, stage: str, data) -> Path:
    dish_dir = INTERMEDIATE_DIR / dish_id
    dish_dir.mkdir(parents=True, exist_ok=True)
    filename = _STAGE_FILENAMES.get(stage, f"{stage}.json")
    path = dish_dir / filename
    path.write_text(json.dumps(_to_jsonable(data), ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def load_stage(dish_id: str, stage: str):
    dish_dir = INTERMEDIATE_DIR / dish_id
    filename = _STAGE_FILENAMES.get(stage, f"{stage}.json")
    path = dish_dir / filename
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))
