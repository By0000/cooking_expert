from __future__ import annotations

import hashlib
import json
from pathlib import Path
from importlib.resources import files

import pytest

from cooking.llm.errors import LLMConfigurationError
from cooking.llm.gateway import LLMGateway


class FakeProvider:
    def __init__(self) -> None:
        self.calls = []

    def complete(self, *, model, messages, max_tokens=None):
        self.calls.append((model, messages, max_tokens))
        return "fixture response"


def test_gateway_routes_through_injected_provider_without_network() -> None:
    provider = FakeProvider()
    gateway = LLMGateway(
        {"fixture": provider},
        config={"providers": {"fixture": {"model": "fixture-model"}}, "routing": {"structure": "fixture"}},
        secrets={"llm": {"providers": {"fixture": {"api_key": "test-only"}}}},
    )
    result = gateway.complete("structure", [{"role": "user", "content": "fixture input"}])
    assert result.text == "fixture response"
    assert result.provider == "fixture"
    assert result.model == "fixture-model"
    assert provider.calls == [("fixture-model", [{"role": "user", "content": "fixture input"}], None)]


def test_gateway_rejects_unconfigured_or_missing_secret() -> None:
    gateway = LLMGateway(
        {},
        config={"providers": {"p": {"model": "m"}}, "routing": {"standardize": "p"}},
        secrets={},
    )
    with pytest.raises(LLMConfigurationError):
        gateway.complete("standardize", [])


def test_gateway_accepts_v2_secret_template_provider_shape() -> None:
    provider = FakeProvider()
    gateway = LLMGateway(
        {"openai": provider},
        config={"providers": {"openai": {}}, "routing": {"standardize": "openai"}},
        secrets={"llm": {"provider": "openai", "api_key": "test-only", "model": "fixture-model", "base_url": "http://fixture.invalid"}},
    )
    assert gateway.complete("standardize", []).text == "fixture response"


def test_provider_http_timeout_comes_from_app_config(monkeypatch) -> None:
    import cooking.llm.gateway as gateway_module

    calls = []

    class Response:
        def raise_for_status(self):
            pass

        def json(self):
            return {"choices": [{"message": {"content": "ok"}}]}

    monkeypatch.setattr(gateway_module, "load_toml", lambda _: {"limits": {"http_request_timeout_seconds": 17}})
    monkeypatch.setattr("httpx.post", lambda *args, **kwargs: (calls.append(kwargs) or Response()))
    gateway = LLMGateway(
        {},
        config={"providers": {"p": {"model": "m", "base_url": "https://fixture.invalid"}}, "routing": {"standardize": "p"}},
        secrets={"llm": {"providers": {"p": {"api_key": "test-only"}}}},
    )
    assert gateway.complete("standardize", []).text == "ok"
    assert calls[0]["timeout"] == 17


def test_external_prompt_bodies_match_frozen_legacy_hashes() -> None:
    root = Path(__file__).resolve().parents[2]
    manifest = json.loads((root / "tests/golden/prompt-migration.sha256.json").read_text(encoding="utf-8"))
    for name, expected in manifest["prompts"].items():
        actual = hashlib.sha256(files("cooking.compiler").joinpath("prompts", name).read_bytes()).hexdigest()
        assert actual == expected, name
