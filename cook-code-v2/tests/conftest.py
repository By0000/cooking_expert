"""Tests never call a real process-fill provider; explicit gateways still override this."""
import json
from types import SimpleNamespace

import pytest


@pytest.fixture(autouse=True)
def offline_process_gateway(monkeypatch):
    class Gateway:
        def complete(self, task, messages):
            payload = json.loads(messages[-1]['content'].split('\nPrevious candidate')[0])
            return SimpleNamespace(text=json.dumps(payload['skeleton'], ensure_ascii=False), provider='test-only', model='offline-skeleton')
    monkeypatch.setattr('cooking.process.service.LLMGateway', Gateway)
