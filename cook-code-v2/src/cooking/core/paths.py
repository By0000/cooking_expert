from __future__ import annotations

import os
from pathlib import Path

from .errors import ConfigurationError


def project_root() -> Path:
    configured = os.environ.get("COOKING_PROJECT_ROOT")
    if configured:
        return Path(configured).expanduser().resolve()
    # Find the source-project marker relative to this module, never relative to CWD.
    for candidate in Path(__file__).resolve().parents:
        if (candidate / "pyproject.toml").is_file():
            return candidate
    raise ConfigurationError("project root is unknown; set COOKING_PROJECT_ROOT explicitly")


def data_root() -> Path:
    configured = os.environ.get("COOKING_DATA_ROOT")
    return Path(configured).expanduser().resolve() if configured else project_root() / "data"


def resolve_dataset_path(key: str = "CULINARY_DATASET_ROOT") -> Path:
    """Resolve external data only from an explicit environment variable."""
    value = os.environ.get(key)
    if not value:
        raise ConfigurationError(f"dataset path is not configured: {key}")
    path = Path(value).expanduser().resolve()
    if not path.exists():
        raise ConfigurationError(f"dataset path does not exist: {key}")
    return path
