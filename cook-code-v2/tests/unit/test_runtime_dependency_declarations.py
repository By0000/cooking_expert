import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def test_runtime_dependency_check_passes():
    completed = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "check_runtime_dependencies.py")],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    )
    assert "httpx, jsonschema" in completed.stdout
