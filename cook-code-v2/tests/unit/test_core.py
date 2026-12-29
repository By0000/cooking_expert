from pathlib import Path
import tomllib

import pytest

from cooking.core.config import load_all
from cooking.core.errors import ConfigurationError, MissingSecretError
from cooking.core.paths import resolve_dataset_path
from cooking.core.secrets import validate_required


def test_committed_config_skeleton_loads() -> None:
    loaded = load_all(root=Path(__file__).resolve().parents[2])
    assert set(loaded) == {"app", "llm", "graph", "devices"}


def test_approved_app_limit_defaults_are_explicit() -> None:
    limits = load_all(root=Path(__file__).resolve().parents[2])["app"]["limits"]
    assert limits == {
        "max_concurrency": 2,
        "http_request_timeout_seconds": 60,
        "max_llm_retry": 2,
    }
    future_limits = load_all(root=Path(__file__).resolve().parents[2])["app"]["future_limits"]
    assert future_limits == {"stage_timeout_seconds": 120, "recipe_timeout_seconds": 600}


def test_dataset_path_requires_explicit_configuration(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("CULINARY_DATASET_ROOT", raising=False)
    with pytest.raises(ConfigurationError, match="CULINARY_DATASET_ROOT"):
        resolve_dataset_path()


def test_required_missing_secret_names_are_reported_not_values() -> None:
    with pytest.raises(MissingSecretError, match="llm.providers.sample.api_key"):
        validate_required(config={"routing": {"compile": "sample"}}, secrets={})


def test_real_secret_file_patterns_are_ignored_but_templates_are_safe() -> None:
    root = Path(__file__).resolve().parents[2]
    ignore = (root / ".gitignore").read_text(encoding="utf-8")
    template = tomllib.loads((root / "secrets.toml.example").read_text(encoding="utf-8"))
    assert "secrets.toml" in ignore and ".env.*" in ignore and "local-secrets.json" in ignore
    assert "!.env.example" in ignore
    assert template["llm"]["api_key"] == ""
    assert template["graph"]["password"] == ""
