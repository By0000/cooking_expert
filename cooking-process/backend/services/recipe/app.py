#!/usr/bin/env python3
"""FastAPI application for the recipe refinement service on port 5001."""

import json
import logging
import os
import queue
import sys
import threading
from pathlib import Path
from typing import Any, Dict, List, Optional

import uvicorn
from dotenv import load_dotenv
from fastapi import Body, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, Field

# backend/services/recipe/ -> backend/services/ -> backend/ -> project root
BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = str(Path(BACKEND_DIR).parent.parent.parent)
sys.path.insert(0, BACKEND_DIR)

load_dotenv(Path(PROJECT_ROOT) / ".env")

from main import process_recipe_streaming_main
from models import ModelLoader

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class RecipeInput(BaseModel):
    """Simple recipe structure shared with CulinaryMaster."""

    name: str = ""
    ingredients: List[Any] = Field(default_factory=list)
    steps: List[Any] = Field(default_factory=list)


class ProcessRecipeRequest(BaseModel):
    recipe: RecipeInput = Field(default_factory=RecipeInput)
    model_type: Optional[str] = None
    model_name: Optional[str] = None
    temperature: float = 0.7


app = FastAPI(
    title="菜谱精细化 API",
    description="将简单菜谱精细化，并通过 SSE 返回处理进度和结果。",
    version="1.0.0",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health", summary="检查菜谱精细化服务状态")
def health_check() -> Dict[str, str]:
    try:
        provider = ModelLoader.resolve_model_type()
        api_key = ModelLoader.get_api_key(provider)
    except ValueError as exc:
        return {
            "status": "warning",
            "message": str(exc),
        }
    if not api_key:
        key_name = ModelLoader.API_KEY_ENV[provider]
        return {"status": "warning", "message": f"{key_name}环境变量未设置"}

    return {
        "status": "healthy",
        "message": f"服务健康，{provider} API密钥已配置",
    }


def error_response(status_code: int, message: str, error: str) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={"success": False, "message": message, "error": error},
    )


@app.post(
    "/api/process",
    summary="流式精细化菜谱",
    response_class=StreamingResponse,
    responses={
        200: {"content": {"text/event-stream": {}}, "description": "SSE 处理事件流"},
        400: {"description": "请求体或菜谱名称无效"},
        500: {"description": "服务端未配置模型 API Key"},
    },
)
def process_recipe(
    payload: Optional[ProcessRecipeRequest] = Body(default=None),
):
    """Process a recipe while preserving the existing SSE event contract."""
    if payload is None:
        return error_response(400, "请求数据为空", "Request body is required")

    recipe_data = payload.recipe
    name = recipe_data.name.strip()
    if not name:
        return error_response(400, "菜谱名称不能为空", "Recipe name is required")

    try:
        model_type = ModelLoader.resolve_model_type(payload.model_type)
    except ValueError as exc:
        return error_response(400, str(exc), "Unsupported model type")
    if not ModelLoader.get_api_key(model_type):
        key_name = ModelLoader.API_KEY_ENV[model_type]
        return error_response(500, f"{key_name}环境变量未设置", "API key not configured")

    ingredients = recipe_data.ingredients
    steps = recipe_data.steps
    logger.info("开始处理食谱: %s", name)

    input_recipe = {
        "name": name,
        "ingredients": ingredients,
        "steps": steps,
    }
    events = queue.Queue()

    def on_progress(stage: str, progress_data: Dict[str, Any]) -> None:
        events.put({"event": "progress", "data": {"stage": stage, **progress_data}})

    def run_processing() -> None:
        try:
            result = process_recipe_streaming_main(
                input_recipe,
                on_progress=on_progress,
                model_type=model_type,
                model_name=payload.model_name,
                temperature=payload.temperature,
            )
            events.put({"event": "complete", "data": result})
        except Exception as exc:
            logger.exception("处理食谱时发生错误")
            events.put({"event": "error", "data": {"message": str(exc)}})
        finally:
            events.put(None)

    threading.Thread(target=run_processing, daemon=True).start()

    def event_stream():
        start_data = {"total_steps": len(steps), "recipe_name": name}
        yield f"event: start\ndata: {json.dumps(start_data, ensure_ascii=False)}\n\n"

        while True:
            item = events.get()
            if item is None:
                break
            yield (
                f"event: {item['event']}\n"
                f"data: {json.dumps(item['data'], ensure_ascii=False)}\n\n"
            )

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=5001)
