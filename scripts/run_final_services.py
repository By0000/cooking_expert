from pathlib import Path
import os
import subprocess
import sys
import time
import urllib.request

root = Path(__file__).resolve().parents[1]
data = root / "cook-code-v2/.tmp/final-check/migrated"
logs = root / "cook-code-v2/.tmp/final-check/logs"
logs.mkdir(parents=True, exist_ok=True)
env = os.environ.copy()
env["COOKING_DATA_ROOT"] = str(data)
env["PYTHONPATH"] = str(root / "cook-data-core/src") + os.pathsep + str(root / "cook-code-v2/src") + os.pathsep + str(root / "cook-database")
commands = [
    ("8003", [sys.executable, "-m", "uvicorn", "apps.api.main:app", "--host", "127.0.0.1", "--port", "8003"], root / "cook-code-v2"),
    ("8004", [sys.executable, "-m", "uvicorn", "backend.main:app", "--host", "127.0.0.1", "--port", "8004"], root / "cook-database"),
    ("5173", ["npm.cmd", "run", "dev", "--", "--host", "127.0.0.1", "--port", "5173", "--strictPort"], root / "cook-code-v2/frontend"),
    ("5174", ["npm.cmd", "run", "dev", "--", "--host", "127.0.0.1", "--port", "5174", "--strictPort"], root / "cook-database"),
]
for port, cmd, cwd in commands:
    out = (logs / f"{port}.out.log").open("w", encoding="utf-8")
    err = (logs / f"{port}.err.log").open("w", encoding="utf-8")
    p = subprocess.Popen(cmd, cwd=cwd, env=env, stdout=out, stderr=err)
    (logs / f"{port}.pid").write_text(str(p.pid), encoding="ascii")
time.sleep(8)
for port in (8003, 8004, 5173, 5174):
    url = f"http://127.0.0.1:{port}" + ("/api/health" if port in (8003, 8004) else "/")
    try:
        with urllib.request.urlopen(url, timeout=5) as response:
            print(port, response.status, response.read(300).decode("utf-8", "replace"))
    except Exception as exc:
        print(port, "ERROR", repr(exc))
print("DATA_ROOT", data)
