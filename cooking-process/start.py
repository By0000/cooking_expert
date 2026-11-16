#!/usr/bin/env python3
"""
Cooking Process Pipeline - 一键启动所有服务

用法:
    python start.py          # 启动所有服务
    python start.py --stop   # 停止所有服务

注意：首次运行前，请在各服务目录下重建虚拟环境：
    cd backend/services/recipe  && python -m venv venv && venv\\Scripts\\pip install -r requirements.txt
    cd backend/services/dag     && python -m venv venv && venv\\Scripts\\pip install -r requirements.txt
    cd backend/services/instruct && python -m venv venv && venv\\Scripts\\pip install -r requirements.txt
"""

import subprocess
import sys
import os
import time
import signal

ROOT_DIR = os.path.dirname(os.path.abspath(__file__))

# 服务配置: (名称, 工作目录, 命令, 端口)
SERVICES = [
    {
        "name": "recipe",
        "cwd": os.path.join(ROOT_DIR, "backend", "services", "recipe"),
        "cmd": [
            os.path.join(ROOT_DIR, "backend", "services", "recipe", "venv", "Scripts", "python.exe"),
            "-m", "uvicorn", "app:app", "--host", "127.0.0.1", "--port", "5001",
        ],
        "port": 5001,
    },
    {
        "name": "dag",
        "cwd": os.path.join(ROOT_DIR, "backend", "services", "dag"),
        "cmd": [os.path.join(ROOT_DIR, "backend", "services", "dag", "venv", "Scripts", "python.exe"), "app.py"],
        "port": 5002,
    },
    {
        "name": "instruct",
        "cwd": os.path.join(ROOT_DIR, "backend", "services", "instruct"),
        "cmd": [os.path.join(ROOT_DIR, "backend", "services", "instruct", "venv", "Scripts", "python.exe"), "run.py"],
        "port": 5003,
    },
    {
        "name": "frontend",
        "cwd": os.path.join(ROOT_DIR, "frontend"),
        "cmd": ["cmd", "/c", "npm", "run", "dev"],
        "port": 3000,
    },
]

processes = []


def is_port_in_use(port):
    """检查端口是否被占用 (Windows)"""
    try:
        result = subprocess.run(
            ["netstat", "-aon"],
            capture_output=True, text=True, timeout=5,
        )
        for line in result.stdout.splitlines():
            if f":{port}" in line and "LISTENING" in line:
                return True
    except Exception:
        pass
    return False


def kill_port(port):
    """杀掉占用指定端口的进程 (Windows)"""
    try:
        result = subprocess.run(
            ["netstat", "-aon"],
            capture_output=True, text=True, timeout=5,
        )
        for line in result.stdout.splitlines():
            if f":{port}" in line and "LISTENING" in line:
                parts = line.strip().split()
                pid = parts[-1]
                subprocess.run(["taskkill", "/PID", pid, "/F"], capture_output=True, timeout=5)
                print(f"  Killed PID {pid} on port {port}")
    except Exception:
        pass


def check_venv(svc):
    """检查服务的 venv 是否存在"""
    python_exe = svc["cmd"][0]
    if not os.path.exists(python_exe):
        svc_name = svc["name"]
        svc_dir = os.path.relpath(svc["cwd"], ROOT_DIR)
        print(f"  [警告] {svc_name} 的虚拟环境不存在，请先运行:")
        print(f"    cd {svc_dir}")
        print(f"    python -m venv venv")
        print(f"    venv\\Scripts\\pip install -r requirements.txt")
        return False
    return True


def cleanup(signum=None, frame=None):
    """停止所有子进程"""
    print("\n正在停止所有服务...")
    for p in processes:
        try:
            p.terminate()
            p.wait(timeout=3)
        except Exception:
            try:
                p.kill()
            except Exception:
                pass
    for svc in SERVICES:
        kill_port(svc["port"])
    print("所有服务已停止。")
    sys.exit(0)


def main():
    print("=" * 55)
    print("  Cooking Process Pipeline — Service Launcher")
    print("=" * 55)
    print()

    signal.signal(signal.SIGINT, cleanup)
    signal.signal(signal.SIGTERM, cleanup)

    # 清理旧进程
    print("[清理] 检查端口 5001, 5002, 5003, 3000...")
    for svc in SERVICES:
        if is_port_in_use(svc["port"]):
            print(f"  端口 {svc['port']} 被占用，正在释放...")
            kill_port(svc["port"])
        else:
            print(f"  端口 {svc['port']} 空闲")
    print("[清理] 完成.\n")

    # 依次启动服务
    for i, svc in enumerate(SERVICES, 1):
        print(f"[{i}/{len(SERVICES)}] 启动 {svc['name']} (端口 {svc['port']})...")
        if svc["name"] != "frontend" and not check_venv(svc):
            continue
        try:
            p = subprocess.Popen(
                svc["cmd"],
                cwd=svc["cwd"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            processes.append(p)
            time.sleep(2)
            if p.poll() is not None:
                print(f"  [错误] {svc['name']} 启动失败!")
            else:
                print(f"  [OK] {svc['name']} 已启动 (PID {p.pid})")
        except FileNotFoundError as e:
            print(f"  [错误] 找不到命令: {e}")
        except Exception as e:
            print(f"  [错误] {svc['name']} 启动异常: {e}")

    print()
    print("=" * 55)
    print("  服务地址")
    print("=" * 55)
    print("  Frontend:    http://localhost:3000")
    print("  recipe API:  http://localhost:5001/api/health")
    print("  dag API:     http://localhost:5002/api/health")
    print("  instruct API:http://localhost:5003/api/v1/pipeline/health")
    print()
    print("  按 Ctrl+C 停止所有服务")
    print("=" * 55)

    # 持续运行，监控子进程状态
    try:
        while True:
            for i, p in enumerate(processes):
                ret = p.poll()
                if ret is not None:
                    print(f"\n[警告] {SERVICES[i]['name']} 已退出 (返回码: {ret})")
            time.sleep(2)
    except KeyboardInterrupt:
        cleanup()


if __name__ == "__main__":
    if "--stop" in sys.argv:
        cleanup()
    else:
        main()
