"""
失败队列：LLM重试耗尽、或流水线中出现无法恢复的异常时，整份菜谱落盘到此，
不把降级的空结构灌入下游（用户决策：失败进入人工处理队列，而不是硬灌图库）。

【可升级点】未来把"人工处理"升级为Agent自动修复时，Agent只需要读取这里的
failed文件、拿到 stage/error/draft 等上下文即可重新驱动 pipeline 中对应阶段，
不需要改这个模块的落盘格式。
"""
import json
import traceback
from pathlib import Path

from config.settings import FAILED_DIR


def failed_file_path(dish_id: str) -> Path:
    return FAILED_DIR / f"{dish_id}_failed.json"


def send_to_failed_queue(dish_id: str, stage: str, error: Exception, context: dict) -> Path:
    FAILED_DIR.mkdir(parents=True, exist_ok=True)
    payload = {
        "dish_id": dish_id,
        "stage": stage,
        "error_type": type(error).__name__,
        "error_message": str(error),
        "traceback": traceback.format_exc(),
        "context": context,       # 出错时刻能拿到的所有上下文（draft/recipe/structured等，视阶段而定）
        "status": "pending_retry",  # pending_retry -> resolved（人工修复后手动重跑或置为resolved）
    }
    path = failed_file_path(dish_id)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    return path
