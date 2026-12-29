from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol
from contextvars import ContextVar
from contextlib import contextmanager

from cooking.core.config import load_toml
from cooking.core.secrets import load_secrets
from .errors import LLMConfigurationError
from cooking.core.timeouts import remaining_stage_seconds


@dataclass(frozen=True)
class LLMResult:
    text: str
    provider: str
    model: str


class Provider(Protocol):
    def complete(self, *, model: str, messages: list[dict[str, str]], max_tokens: int | None = None) -> str: ...


class LLMGateway:
    def __init__(self, providers: dict[str, Provider] | None = None, *, config: dict | None = None, secrets: dict | None = None):
        self._providers = providers or {}
        self._config = config if config is not None else load_toml("llm.toml")
        self._secrets = secrets if secrets is not None else load_secrets()

    def complete(self, task: str, messages: list[dict[str, str]], *, max_tokens: int | None = None) -> LLMResult:
        remaining_stage_seconds(60)
        provider, provider_name, model = self._resolve(task)
        return LLMResult(provider.complete(model=model, messages=messages, max_tokens=max_tokens), provider_name, model)

    def tool_turn(self, task: str, messages: list[dict], tools: list[dict]) -> dict:
        remaining_stage_seconds(60)
        provider, _, model = self._resolve(task)
        if not hasattr(provider, "complete_tools"):
            raise LLMConfigurationError("Configured provider does not support tool calling")
        return provider.complete_tools(model=model, messages=messages, tools=tools)

    def _resolve(self, task: str):
        routing = self._config.get("routing", {})
        provider_name = routing.get(task)
        providers_config = self._config.get("providers", {})
        provider_config = providers_config.get(provider_name, {}) if provider_name else {}
        llm_secrets = self._secrets.get("llm", {})
        nested_secret = llm_secrets.get("providers", {}).get(provider_name, {}) if provider_name else {}
        flat_secret = llm_secrets if llm_secrets.get("provider") == provider_name else {}
        model = provider_config.get("model") or flat_secret.get("model")
        base_url = provider_config.get("base_url") or flat_secret.get("base_url", "")
        key = nested_secret.get("api_key") or flat_secret.get("api_key")
        if not provider_name or not model or not key:
            raise LLMConfigurationError(f"LLM task is not configured: {task}")
        provider = self._providers.get(provider_name)
        if provider is None:
            request_timeout = remaining_stage_seconds(float(load_toml("app.toml").get("limits", {}).get("http_request_timeout_seconds", 60)))
            provider_kind = provider_config.get("kind", "openai_compat")
            if provider_kind == "anthropic":
                from .providers.anthropic import AnthropicProvider

                provider = AnthropicProvider(base_url=base_url, api_key=key, timeout=request_timeout)
            elif provider_kind == "openai_compat":
                from .providers.openai_compat import OpenAICompatibleProvider

                provider = OpenAICompatibleProvider(base_url=base_url, api_key=key, timeout=request_timeout)
            else:
                raise LLMConfigurationError(f"unsupported LLM provider kind: {provider_kind}")
        return provider, provider_name, model


_default_gateway: LLMGateway | None = None
_call_observer = ContextVar('llm_call_observer', default=None)


@contextmanager
def observe_calls(records):
    token = _call_observer.set(records)
    try:
        yield
    finally:
        _call_observer.reset(token)


def set_default_gateway(gateway: LLMGateway | None) -> None:
    global _default_gateway
    _default_gateway = gateway


def call_llm(task: str, system: str, user_prompt: str, max_tokens: int | None = None) -> str:
    global _default_gateway
    if _default_gateway is None:
        _default_gateway = LLMGateway()
    observer = _call_observer.get()
    try:
        result = _default_gateway.complete(task, [{"role": "system", "content": system}, {"role": "user", "content": user_prompt}], max_tokens=max_tokens)
    except Exception:
        if observer is not None:
            observer.append({'task': task, 'failed': True})
        raise
    if observer is not None:
        observer.append({'task': task, 'provider': result.provider, 'model': result.model})
    return result.text
