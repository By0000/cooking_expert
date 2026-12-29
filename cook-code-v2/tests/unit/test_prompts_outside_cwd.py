import os
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def test_compiler_import_and_prompt_execution_from_non_project_cwd():
    src = ROOT / "src"
    code = (
        "import sys; "
        f"sys.path.insert(0, {str(src)!r}); "
        "from cooking.compiler.pipeline import compile_recipe; "
        "from cooking.compiler.prompt_loader import load_prompt; "
        "assert callable(compile_recipe); "
        "assert load_prompt('refine.system.md')"
    )
    env = os.environ.copy()
    env.pop("COOKING_PROJECT_ROOT", None)
    completed = subprocess.run([sys.executable, "-c", code], cwd=Path(sys.prefix), env=env, capture_output=True, text=True)
    assert completed.returncode == 0, completed.stderr
