from __future__ import annotations

from pathlib import Path
import tomllib
from typing import Any

from .errors import ConfigurationError
from .paths import project_root


def load_toml(name: str, *, root: Path | None = None) -> dict[str, Any]:
    """Load a committed TOML config file without importing application code."""
    if Path(name).name != name or not name.endswith(".toml"):
        raise ConfigurationError(f"invalid config name: {name}")
    path = (root or project_root()) / "config" / name
    try:
        with path.open("rb") as stream:
            return tomllib.load(stream)
    except FileNotFoundError as exc:
        raise ConfigurationError(f"missing config file: config/{name}") from exc


def load_all(*, root: Path | None = None) -> dict[str, dict[str, Any]]:
    names = ("app.toml", "llm.toml", "graph.toml", "devices.toml")
    return {name[:-5]: load_toml(name, root=root) for name in names}
