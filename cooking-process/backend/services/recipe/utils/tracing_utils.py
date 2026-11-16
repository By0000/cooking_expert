import functools
import uuid
from typing import Any, Dict, Optional, Callable
import logging

logger = logging.getLogger(__name__)


def create_run_metadata(recipe_name: str, task_type: str, step_index: int = None) -> Dict[str, Any]:
    """创建运行元数据"""
    metadata = {
        "recipe_name": recipe_name,
        "task_type": task_type,
        "timestamp": str(uuid.uuid4()),
        "system": "recipe-processing"
    }

    if step_index is not None:
        metadata["step_index"] = step_index

    return metadata
