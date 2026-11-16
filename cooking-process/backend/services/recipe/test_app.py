import json
import sys
import types

from fastapi.testclient import TestClient

main_stub = types.ModuleType("main")
main_stub.process_recipe_streaming_main = lambda *_args, **_kwargs: {}
sys.modules.setdefault("main", main_stub)

import app as recipe_app


client = TestClient(recipe_app.app)


def test_health_reports_missing_key(monkeypatch):
    monkeypatch.delenv("DASHSCOPE_API_KEY", raising=False)
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    monkeypatch.delenv("RECIPE_LLM_PROVIDER", raising=False)

    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json()["status"] == "warning"


def test_process_rejects_empty_recipe_name(monkeypatch):
    monkeypatch.setenv("DASHSCOPE_API_KEY", "test-key")
    monkeypatch.setenv("RECIPE_LLM_PROVIDER", "tongyi")

    response = client.post("/api/process", json={"recipe": {}})

    assert response.status_code == 400
    assert response.json()["error"] == "Recipe name is required"


def test_process_streams_existing_event_contract(monkeypatch):
    monkeypatch.setenv("DASHSCOPE_API_KEY", "test-key")
    monkeypatch.setenv("RECIPE_LLM_PROVIDER", "tongyi")

    def fake_process(recipe, on_progress, **_options):
        on_progress("shape", {"progress": 50})
        return {**recipe, "steps": ["精细化步骤"]}

    monkeypatch.setattr(recipe_app, "process_recipe_streaming_main", fake_process)
    response = client.post(
        "/api/process",
        json={
            "recipe": {
                "name": "测试菜",
                "ingredients": ["食材"],
                "steps": ["原始步骤"],
            }
        },
    )

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    assert "event: start" in response.text
    assert "event: progress" in response.text
    assert "event: complete" in response.text
    complete_data = response.text.split("event: complete\ndata: ", 1)[1].split("\n\n", 1)[0]
    assert json.loads(complete_data)["steps"] == ["精细化步骤"]


def test_deepseek_provider_uses_its_api_key_and_model(monkeypatch):
    from models import ModelLoader

    class FakeChatOpenAI:
        def __init__(self, **kwargs):
            self.kwargs = kwargs

    monkeypatch.setenv("DEEPSEEK_API_KEY", "deepseek-test-key")
    monkeypatch.setenv("RECIPE_LLM_MODEL", "deepseek-chat")
    monkeypatch.setitem(sys.modules, "langchain_openai", types.SimpleNamespace(ChatOpenAI=FakeChatOpenAI))

    model = ModelLoader.load_model("deepseek")

    assert model.kwargs["api_key"] == "deepseek-test-key"
    assert model.kwargs["model"] == "deepseek-chat"
    assert model.kwargs["base_url"] == "https://api.deepseek.com"


def test_health_uses_configured_deepseek_key(monkeypatch):
    monkeypatch.setenv("RECIPE_LLM_PROVIDER", "deepseek")
    monkeypatch.setenv("DEEPSEEK_API_KEY", "deepseek-test-key")

    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json()["status"] == "healthy"
    assert "deepseek" in response.json()["message"]
