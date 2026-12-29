from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class DataPaths:
    """Explicit data locations; constructing a repository never guesses a new database."""

    root: Path
    database: Path
    blobs: Path

    @classmethod
    def from_root(cls, root: str | Path) -> "DataPaths":
        value = Path(root).expanduser().resolve()
        return cls(value, value / "registry.sqlite3", value / "assets")


def resolve_data_paths(*, project_root: str | Path | None = None, data_root: str | Path | None = None,
                       create: bool = False) -> DataPaths:
    """Resolve one explicit data root.

    ``COOKING_DATA_ROOT`` wins when supplied. Missing roots fail by default so a
    typo cannot silently create a second business database.
    """
    configured = data_root or os.environ.get("COOKING_DATA_ROOT")
    if configured:
        paths = DataPaths.from_root(configured)
    else:
        base = Path(project_root or os.environ.get("COOKING_PROJECT_ROOT", Path.cwd())).expanduser().resolve()
        paths = DataPaths.from_root(base / "var" / "graph-demo")
    if not create and not paths.database.exists():
        raise FileNotFoundError(f"shared registry does not exist: {paths.database}")
    if create:
        paths.root.mkdir(parents=True, exist_ok=True)
        paths.blobs.mkdir(parents=True, exist_ok=True)
    return paths
