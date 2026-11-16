"""
阶段6：人工审核队列。当前版本审核方式是"落盘 + 人工编辑JSON文件"，不做Agent/UI，
但接口设计成未来可以无缝换成Agent自主审核或前端表单审核。

落盘内容 = 待审核的完整中间产物 + issue列表 + 一个占位的 "resolution" 字段
（人工/未来Agent 在这个字段里填写修复决定，pipeline 重跑时读取生效）。

【可升级点】把 send_to_review / apply_resolution 换成调用一个审核 Agent 即可，
上游 pipeline.py 调用方式不需要变——这是本模块存在的核心目的。
"""
import json
from pathlib import Path

from config.settings import REVIEW_DIR


def review_file_path(dish_id: str) -> Path:
    return REVIEW_DIR / f"{dish_id}_review.json"


def send_to_review(dish_id: str, recipe: dict, structured: dict, issues: list[dict]) -> Path:
    """把待审核数据落盘，返回文件路径。当前版本流水线到此为止，等待人工介入后手动重跑。"""
    REVIEW_DIR.mkdir(parents=True, exist_ok=True)
    payload = {
        "dish_id": dish_id,
        "status": "pending_review",     # pending_review -> resolved（人工修改后手动置为resolved）
        "recipe": recipe,
        "structured": structured,
        "issues": issues,
        "resolution": {
            "note": "人工在此填写修复说明；如需直接改数据，修改上面 structured 字段后把 status 改为 resolved",
        },
    }
    path = review_file_path(dish_id)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def load_resolved_review(dish_id: str) -> dict | None:
    """读取人工已处理完的审核文件（status=="resolved"才返回，否则返回None表示还没处理完）。"""
    path = review_file_path(dish_id)
    if not path.exists():
        return None
    payload = json.loads(path.read_text(encoding="utf-8"))
    if payload.get("status") != "resolved":
        return None
    return payload
