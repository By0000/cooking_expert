"""
后端公共日志配置

用法：
    from shared.logging_setup import get_logger
    logger = get_logger(__name__)
"""

import logging
import os
from pathlib import Path


def get_logger(name: str, log_file: str | None = None, level: str = "INFO") -> logging.Logger:
    """
    返回配置好的 logger。

    Args:
        name: logger 名称，通常传 __name__
        log_file: 可选日志文件路径；为 None 时只输出到控制台
        level: 日志级别字符串，默认 INFO
    """
    logger = logging.getLogger(name)
    if logger.handlers:
        return logger

    logger.setLevel(getattr(logging, level.upper(), logging.INFO))
    fmt = logging.Formatter("%(asctime)s - %(name)s - %(levelname)s - %(message)s")

    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(fmt)
    logger.addHandler(stream_handler)

    if log_file:
        log_path = Path(log_file)
        log_path.parent.mkdir(parents=True, exist_ok=True)
        file_handler = logging.FileHandler(log_path, encoding="utf-8")
        file_handler.setFormatter(fmt)
        logger.addHandler(file_handler)

    return logger
