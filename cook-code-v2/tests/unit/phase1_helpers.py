"""Small scripted providers exercise the real Compiler without network calls."""
import copy
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "compiler_legacy"))
from compiler_legacy.conftest import FakeLLM
from test_pipeline_integration import _register_full_success_handlers

from cooking.compiler import pipeline
from cooking.infra.asset_store import AssetStore
from cooking.infra.registry.sqlite import SQLiteAssetRepository
from cooking.recipes.service import RecipeService
from cooking.reviews.service import ReviewService

RAW = {"name": "青椒炒肉丝", "ingredients": ["青椒 150克", "猪肉 500克"], "steps": ["切配", "炒制", "装盘"]}


@pytest.fixture
def business(tmp_path, monkeypatch):
    fake = FakeLLM()
    _register_full_success_handlers(fake)
    monkeypatch.setattr("cooking.compiler.json_utils.call_llm", fake)
    monkeypatch.setattr("cooking.compiler.refine.base_task.call_llm", fake)
    store = AssetStore(SQLiteAssetRepository(tmp_path / "registry.sqlite3", tmp_path / "assets"))
    yield store, RecipeService(store), ReviewService(store), fake
    store.repository.close()


def pending_result(fake, monkeypatch):
    original = pipeline.structure_recipe

    def invalid(*args, **kwargs):
        result = original(*args, **kwargs)
        first = next(iter(result["steps"].values()))[0]
        first["depends_on"] = [first["step_id"]]
        return result

    with monkeypatch.context() as scoped:
        scoped.setattr(pipeline, "structure_recipe", invalid)
        result = pipeline.compile_recipe(raw_content=copy.deepcopy(RAW), input_type="structured_json")
    assert result.status == "pending_review", result.failure
    return result


def fixed_review(row):
    structured = copy.deepcopy(row["structured"])
    first = next(iter(structured["steps"].values()))[0]
    first["depends_on"] = []
    return structured
