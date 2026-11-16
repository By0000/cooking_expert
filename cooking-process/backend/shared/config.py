"""
后端公共配置加载器

从项目根目录的 .env 文件加载所有服务共用的环境变量。
各服务可直接 import 此模块，也可继续使用自身目录的 .env。
"""

import os
from pathlib import Path
from dotenv import load_dotenv

# backend/shared/ → backend/ → project root
PROJECT_ROOT = Path(__file__).parent.parent.parent

def load_root_env():
    """加载项目根目录的 .env 文件"""
    env_path = PROJECT_ROOT / ".env"
    load_dotenv(env_path, override=False)


# 模块导入时自动加载
load_root_env()

# --- Stage 1: Recipe 服务 ---
DASHSCOPE_API_KEY: str = os.getenv("DASHSCOPE_API_KEY", "")

# --- Stage 2: DAG 服务 ---
OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")
OPENAI_BASE_URL: str = os.getenv("OPENAI_BASE_URL", "")
OPENAI_MODEL: str = os.getenv("OPENAI_MODEL", "qwen-max")

# --- 公共 ---
FLASK_DEBUG: bool = os.getenv("FLASK_DEBUG", "True").lower() == "true"
