"""Focused pytest entrypoint using normal workspace directories on managed Windows."""
from pathlib import Path
import sys
import uuid

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


class WorkspaceDirectories:
    @pytest.fixture
    def tmp_path(self):
        path = ROOT / ".tmp" / "phase1-tests" / uuid.uuid4().hex
        path.mkdir(parents=True)
        return path


if __name__ == "__main__":
    paths = sys.argv[1:] or [
        "tests/unit/test_recipe_management.py", "tests/unit/test_review_workflow.py",
        "tests/unit/test_asset_store.py", "tests/unit/test_agent_integration.py",
        "tests/compiler_legacy/test_pipeline_recovery.py", "tests/compiler_legacy/test_pipeline_branches.py",
        "tests/boundary/test_no_destructive_routes.py",
    ]
    raise SystemExit(pytest.main([*paths, "-q", "-p", "no:cacheprovider"], plugins=[WorkspaceDirectories()]))
