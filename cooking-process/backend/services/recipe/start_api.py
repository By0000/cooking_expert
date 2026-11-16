#!/usr/bin/env python3
"""Start the recipe FastAPI application with the local virtual environment."""

import os
import subprocess
import sys

BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))

if sys.platform == "win32":
    VENV_PYTHON = os.path.join(BACKEND_DIR, "venv", "Scripts", "python.exe")
else:
    VENV_PYTHON = os.path.join(BACKEND_DIR, "venv", "bin", "python")


def main() -> None:
    print("启动食谱处理 FastAPI 服务...")

    if not os.path.exists(VENV_PYTHON):
        print("虚拟环境不存在，请先创建: python -m venv venv")
        sys.exit(1)

    provider = os.environ.get("RECIPE_LLM_PROVIDER", "tongyi").lower()
    key_name = {"tongyi": "DASHSCOPE_API_KEY", "deepseek": "DEEPSEEK_API_KEY"}.get(provider)
    if not key_name:
        print(f"警告: 不支持的模型类型 {provider}")
    elif not os.environ.get(key_name):
        print(f"警告: {key_name} 环境变量未设置")
    else:
        print(f"{provider} API 密钥已配置")

    print("访问地址: http://localhost:5001")
    print("接口文档: http://localhost:5001/docs")
    result = subprocess.run(
        [
            VENV_PYTHON,
            "-m",
            "uvicorn",
            "app:app",
            "--host",
            "0.0.0.0",
            "--port",
            "5001",
        ],
        cwd=BACKEND_DIR,
        check=False,
    )
    sys.exit(result.returncode)


if __name__ == "__main__":
    main()
