"""
后端服务启动入口

用法:
    python run.py              # 启动 API 服务器
    python run.py --help       # 查看帮助
"""

import sys
import os

# 将 backend 目录加入 Python 路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from api.app import create_app, main


if __name__ == "__main__":
    main()
