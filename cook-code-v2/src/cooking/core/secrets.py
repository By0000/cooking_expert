from __future__ import annotations

import os
from pathlib import Path
import tomllib
from typing import Any

from .errors import MissingSecretError
from .paths import project_root


def load_secrets(path: Path | None = None) -> dict[str, Any]:
    target = path or Path(os.environ.get("COOKING_SECRETS_FILE", str(project_root() / "secrets.toml")))
    if not target.exists():
        return {}
    with target.open("rb") as stream:
        return tomllib.load(stream)


def validate_required(*, config: dict[str, Any] | None = None, secrets: dict[str, Any] | None = None) -> None:
    """Validate only providers explicitly referenced by routing."""
    config = config or {}
    secrets = secrets if secrets is not None else load_secrets()
    providers = config.get("routing", {})
    provider_values = secrets.get("llm", {}).get("providers", {})
    missing: list[str] = []
    for task, provider in providers.items():
        if not provider_values.get(provider, {}).get("api_key"):
            missing.append(f"llm.providers.{provider}.api_key (for {task})")
    graph = secrets.get("graph", {})
    if config.get("graph", {}).get("uri") and not graph.get("password"):
        missing.append("graph.password")
    if missing:
        raise MissingSecretError("missing required secrets: " + ", ".join(missing))
