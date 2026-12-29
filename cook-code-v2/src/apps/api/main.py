from __future__ import annotations

from cook_data_core.devices import device_response, display_name
import asyncio
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout
import json
import os
import threading
import uuid
from pathlib import Path
from urllib.parse import quote
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, StreamingResponse, JSONResponse, Response
from pydantic import BaseModel, Field

from cooking.recipes.service import RecipeService, RecipeOperationError
from cooking.recipes.refined_store import latest_refined
from cooking.reviews.service import ReviewService
from cooking.infra.asset_store import DuplicateRecipeConflict
from cooking.devices.service import build_execution
from cooking.execution.tasks import Tasks, TaskError, review_info
from cooking.domain.assets.envelope import AssetRef
from cooking.graph.service import find_recipes, project_recipe, query_recipe
from cooking.graph.legacy_source import recipe_graph_json, GraphJSONError
from cooking.graph.store import ensure_graph_file, GraphFileError, compatibility
from cooking.graph.legacy_json import serialize_legacy_graph_json
from cooking.graph.layered_svg import render_layered_svg
from cooking.infra.asset_store import AssetStore
from cooking.infra.registry import SQLiteAssetRepository
from cook_data_core.config import DataPaths
from cooking.core.config import load_all
from cooking.agent.service import AgentService, AgentUnavailable
from cooking.kb.service import KnowledgeBaseService, KBError

ROOT = Path(__file__).resolve().parents[3]
VAR = ROOT / "var" / "graph-demo"
DATA_PATHS = DataPaths.from_root(os.environ.get("COOKING_DATA_ROOT") or VAR)
DB, BLOBS = DATA_PATHS.database, DATA_PATHS.blobs
app = FastAPI(title="Cooking V2", version="2.9.0")
app.mount("/videos", StaticFiles(directory=ROOT / "frontend/public/videos", check_dir=False), name="videos")
app.mount("/assets", StaticFiles(directory=ROOT / "frontend" / "dist" / "assets", check_dir=False), name="frontend-assets")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
_jobs: dict[str, dict[str, Any]] = {}
_jobs_lock = threading.Lock()
_job_slots = threading.BoundedSemaphore(max(1, int(load_all()["app"].get("limits", {}).get("max_concurrency", 2))))


class RecipeInput(BaseModel):
    raw_content: Any = None
    input_type: str = Field(default="structured_json", pattern="^(structured_json|text|markdown)$")
    file_path: str = Field(default="", max_length=0)
    source_name: str = Field(default="", max_length=200)
    target_recipe_id: str | None = None
    edit_layer: str = Field(default="raw", pattern="^(raw|refined)$")
    refined: dict[str, Any] | None = None


class RecipeMetadataInput(BaseModel):
    category: str | None = Field(default=None, max_length=100)
    tags: list[str] | None = None


class ReviewInput(BaseModel):
    structured: dict[str, Any] | None = None
    note: str = Field(default="", max_length=4000)


class DeleteInput(BaseModel):
    reason: str = Field(default="", max_length=1000)


class ExecutionInput(BaseModel):
    device_id: str = Field(pattern="^(btbu_robot|midea_steam_roast|openfire_household)$")
    device_spec: dict[str, Any] | None = None


class AgentInput(BaseModel):
    message: str = Field(min_length=1, max_length=4000)


class KBEditInput(BaseModel):
    base_revision: int = Field(gt=0)
    selector: dict[str, Any] = Field(default_factory=dict)
    changes: dict[str, Any] = Field(default_factory=dict)
    reason: str = Field(default="", max_length=1000)


class KBArchiveInput(BaseModel):
    base_revision: int = Field(gt=0)
    reason: str = Field(default="", max_length=1000)


def _store() -> AssetStore:
    return AssetStore(SQLiteAssetRepository(DB, BLOBS))


def _agent() -> AgentService:
    return AgentService(_store)


def _refs(store: AssetStore, recipe_id: str):
    current = store.repository.latest_for_recipe(recipe_id)
    if current["recipe"] is None:
        raise HTTPException(404, f"recipe not found: {recipe_id}")
    return current["recipe"], current["process"]


@app.get("/api/health")
def health() -> dict[str, Any]:
    configs = load_all()
    graph_cfg = configs["graph"].get("graph", {})
    agent = _agent().health()
    return {"status": "ok", "version": app.version, "capabilities": {
        "compiler": "REAL", "asset_store": "REAL", "devices": "REAL",
        "neo4j": "REAL" if graph_cfg.get("uri") else "EXPERIMENTAL",
        "llm": "REAL" if agent["llm_configured"] else "MOCK"},
        "neo4j_sync": "configured" if graph_cfg.get("uri") else "offline"}


@app.get("/api/agent/health")
def agent_health() -> dict[str, Any]:
    return _agent().health()


@app.get("/api/agent/tools")
def agent_tool_list() -> list[dict[str, str]]:
    return [{"name": item.name, "description": item.description} for item in __import__("cooking.agent.service", fromlist=["agent_tools"]).agent_tools()]


class TaskInput(BaseModel):
    recipe_id: str
    device_id: str
    process_asset_id: str | None = None
    process_revision: int | None = Field(None, gt=0)


class ArtifactInput(BaseModel):
    artifact_asset_id: str | None = None
    artifact_revision: int | None = Field(None, gt=0)
    generate: bool = False


@app.get("/api/execution-tasks")
def tasks():
    return _business_call(lambda store: Tasks(store).list_tasks())


@app.post("/api/execution-tasks")
def create_task(payload: TaskInput):
    return _business_call(lambda store: Tasks(store).create_task(**payload.model_dump()))


@app.get("/api/execution-tasks/{task_id}")
def task_detail(task_id: str):
    return _business_call(lambda store: Tasks(store).get_task(task_id))


@app.post("/api/execution-tasks/{task_id}/artifact")
def attach(task_id: str, payload: ArtifactInput):
    return _business_call(lambda store: Tasks(store).attach_artifact(task_id, **payload.model_dump()))


@app.post("/api/execution-tasks/{task_id}/acknowledge")
def acknowledge(task_id: str):
    return _business_call(lambda store: Tasks(store).acknowledge(task_id))


@app.post("/api/execution-tasks/{task_id}/wait-for-device")
def wait_for_device(task_id: str):
    return _business_call(lambda store: Tasks(store).wait_for_device(task_id))


@app.post("/api/execution-tasks/{task_id}/cancel")
def cancel_task(task_id: str):
    return _business_call(lambda store: Tasks(store).cancel(task_id))


@app.get("/api/devices")
def devices(q: str = ""):
    return device_response(q)


@app.get("/api/config/status")
def config_status() -> dict[str, Any]:
    configs = load_all()
    agent = _agent().health()
    return {"llm": agent, "neo4j": {"configured": bool(configs["graph"].get("graph", {}).get("uri")), "mode": "sync" if configs["graph"].get("graph", {}).get("uri") else "offline"},
            "asset_store": {"database": str(DB), "blobs": str(BLOBS)}}


@app.get("/api/assets/{kind}/{asset_id:path}")
def asset(kind: str, asset_id: str, revision: int | None = None) -> JSONResponse:
    store = _store()
    try:
        return JSONResponse(store.read_asset(kind, asset_id, revision))
    except (KeyError, ValueError) as exc:
        raise HTTPException(404, str(exc)) from exc
    finally:
        store.repository.close()


@app.post("/api/agent/chat")
def agent_chat(payload: AgentInput) -> dict[str, Any]:
    try:
        return _agent().chat(payload.message)
    except AgentUnavailable as exc:
        raise HTTPException(400, str(exc)) from exc


@app.post("/api/agent/jobs", status_code=202)
def agent_job(payload: AgentInput) -> dict[str, str]:
    if not _job_slots.acquire(blocking=False):
        raise HTTPException(429, "任务并发数已达上限，请稍后重试")
    job_id = uuid.uuid4().hex
    with _jobs_lock:
        _jobs[job_id] = {"status": "queued", "events": [], "kind": "agent"}

    def run() -> None:
        def progress(stage: str, message: str) -> None:
            with _jobs_lock:
                _jobs[job_id]["events"].append({"event": "tool", "stage": stage, "message": message})
        try:
            with _jobs_lock: _jobs[job_id]["status"] = "running"
            result = _agent().chat(payload.message, progress=progress)
            with _jobs_lock:
                _jobs[job_id].update(status="complete", result=result)
                _jobs[job_id]["events"].append({"event": "complete", "result": result})
        except Exception as exc:
            with _jobs_lock:
                _jobs[job_id].update(status="failed", error="任务处理异常，请重试")
                _jobs[job_id]["events"].append({"event": "error", "message": "任务处理异常，请重试"})
        finally:
            _job_slots.release()
    threading.Thread(target=run, daemon=True).start()
    return {"job_id": job_id, "status": "queued"}


def _business_call(callback):
    store = _store()
    try:
        return callback(store)
    except TaskError as exc:
        raise HTTPException(exc.status, {"message": str(exc), "code": "out_of_scope" if exc.status == 403 else "task_error"}) from exc
    except KeyError as exc:
        raise HTTPException(404, "菜谱或审核任务不存在") from exc
    except DuplicateRecipeConflict as exc:
        raise HTTPException(409, {"status": "duplicate_conflict", "recipe_id": exc.recipe_id,
                                  "existing_revision": exc.existing_revision, "message": str(exc)}) from exc
    except RecipeOperationError as exc:
        raise HTTPException(409, {"status": exc.code, "message": str(exc)}) from exc
    except (ValueError, TypeError) as exc:
        raise HTTPException(422, "输入结构不正确，请检查字段") from exc
    except Exception as exc:
        raise HTTPException(500, "业务处理异常，可稍后重试") from exc
    finally:
        store.repository.close()


def _kb_call(callback):
    store = _store()
    try:
        return callback(KnowledgeBaseService(store))
    except KBError as exc:
        raise HTTPException(exc.status, {"code": exc.code, "message": str(exc), "detail": exc.detail}) from exc
    except (KeyError, FileNotFoundError) as exc:
        raise HTTPException(404, {"code": "not_found", "message": "知识库记录不存在"}) from exc
    except ValueError as exc:
        raise HTTPException(422, {"code": "invalid_data", "message": str(exc)}) from exc
    finally:
        store.repository.close()


@app.get("/api/kb/records")
def kb_records(layer: str = "raw", q: str = "", recipe_id: str = "", device_id: str = "", state: str = "current", page: int = 1, page_size: int = 20):
    return _kb_call(lambda kb: kb.list(layer, q, recipe_id, device_id, state, page, page_size))


@app.get("/api/kb/records/{key}")
def kb_record(key: str):
    return _kb_call(lambda kb: kb.detail(key))


@app.get("/api/kb/records/{key}/impact")
def kb_record_impact(key: str):
    def run(kb):
        layer, aid, revision = kb.decode_key(key)
        rows = kb.repo.connection.execute("SELECT edge_kind,src_asset_id,src_revision,dst_asset_id,dst_revision FROM edges WHERE (src_asset_id=? AND src_revision=?) OR (dst_asset_id=? AND dst_revision=?)", (aid, revision, aid, revision)).fetchall()
        active = kb.repo.connection.execute("SELECT task_id,status,device_id FROM execution_tasks WHERE (process_asset_id=? AND process_revision=?) OR (artifact_asset_id=? AND artifact_revision=?)", (aid, revision, aid, revision)).fetchall()
        return {"key": key, "layer": layer, "references": [dict(r) for r in rows], "active_tasks": [dict(r) for r in active], "archived": kb._archived(layer, aid, revision), "allowed": not any(r["status"] not in {"cancelled"} for r in active)}
    return _kb_call(run)


@app.patch("/api/kb/records/{key}")
def kb_edit(key: str, payload: KBEditInput):
    return _kb_call(lambda kb: kb.edit(key, payload.base_revision, payload.selector, payload.changes, payload.reason))


@app.delete("/api/kb/records/{key}")
def kb_archive(key: str, base_revision: int, reason: str = ""):
    return _kb_call(lambda kb: kb.archive(key, base_revision, reason))


@app.post("/api/kb/records/{key}/restore")
def kb_restore(key: str):
    return _kb_call(lambda kb: kb.restore(key))


@app.get("/api/kb/graphs/{recipe_id}")
def kb_graphs(recipe_id: str):
    return _kb_call(lambda kb: kb.graphs(recipe_id))


@app.get("/api/recipes")
def recipes(q: str = "", category: str = "", tag: str = "", asset_state: str = "", freshness: str = "", include_deleted: bool = False):
    return _business_call(lambda store: RecipeService(store).list_recipes(q, category, tag, asset_state, freshness, include_deleted))


@app.post("/api/recipes")
def create_recipe(payload: RecipeInput):
    if payload.target_recipe_id or payload.edit_layer != "raw":
        raise HTTPException(422, "新建接口不接受编辑目标")
    return _save_raw_job(payload)['result']



@app.patch("/api/recipes/{recipe_id}")
def update_recipe_metadata(recipe_id: str, payload: RecipeMetadataInput):
    if payload.category is None and payload.tags is None:
        raise HTTPException(422, "请提供分类或标签")
    return _business_call(lambda store: RecipeService(store).update_metadata(recipe_id, **payload.model_dump()))


@app.post("/api/recipes/{recipe_id}/raw", status_code=202)
def edit_raw(recipe_id: str, payload: RecipeInput):
    detail = _business_call(lambda store: RecipeService(store).detail(recipe_id))
    if detail["deleted"] or not detail["editable"]["raw"]:
        raise HTTPException(409, "菜谱已删除或历史编号不兼容，请恢复或作为新菜谱导入")
    return submit_job(payload.model_copy(update={"target_recipe_id": recipe_id, "edit_layer": "raw"}))


@app.post("/api/recipes/{recipe_id}/refined", status_code=202)
def edit_refined(recipe_id: str, payload: RecipeInput):
    from cook_data_core import refinement as r
    def save(store):
        with store.repository.atomic():
            source = store.repository.latest_for_recipe(recipe_id)['recipe']
            if source is None or r.deleted(store.repository, source):
                raise HTTPException(409, 'Recipe is missing or deleted')
            current = r.head(store.repository, recipe_id)
            value = {**(current['value'] if current else source.payload.get('refined') or {}), **(payload.refined or {}), 'dish_id': recipe_id}
            ref, _ = r.save_result(store.repository, source, value, method='manual')
            return {'status': 'ok', 'recipe_id': recipe_id, 'revision': ref.revision, 'refinement_status': 'manual'}
    result = _business_call(save)
    jid = uuid.uuid4().hex
    with _jobs_lock:
        _jobs[jid] = {'status': 'complete', 'result': result, 'events': [{'event': 'complete', 'result': result}]}
    return {'job_id': jid, 'status': 'complete'}


@app.get('/api/recipes/{recipe_id}/refined')
def refined_snapshot(recipe_id: str):
    from cook_data_core.refinement import head
    result = _business_call(lambda store: head(store.repository, recipe_id) or latest_refined(store.repository, recipe_id))
    if result is None:
        raise HTTPException(404, '该菜谱尚无独立精细化快照')
    return result


@app.post('/api/recipes/{recipe_id}/refine', status_code=202)
def refine_recipe_job(recipe_id: str, payload: RecipeInput):
    detail = _business_call(lambda store: RecipeService(store).detail(recipe_id))
    if detail['deleted'] or not detail['editable']['raw']:
        raise HTTPException(409, '该菜谱不可重新精细化，请先恢复或核对编号')
    raw = payload.raw_content if payload.raw_content is not None else detail['layers']['raw']
    if raw is None or not raw:
        raise HTTPException(409, '缺少原始菜谱，不能启动精细化')
    input_type = 'structured_json' if isinstance(raw, dict) else 'markdown' if str(raw).lstrip().startswith('#') else 'text'
    return submit_job(payload.model_copy(update={'raw_content': raw, 'input_type': input_type, 'target_recipe_id': recipe_id, 'edit_layer': 'raw'}))


@app.post("/api/recipes/{recipe_id}/soft-delete")
def soft_delete(recipe_id: str, payload: DeleteInput):
    result = _business_call(lambda store: RecipeService(store).update_metadata(recipe_id, deleted=True, reason=payload.reason))
    return {**result, "status": "deleted"}


@app.post("/api/recipes/{recipe_id}/restore")
def restore_recipe(recipe_id: str):
    return {**_business_call(lambda store: RecipeService(store).update_metadata(recipe_id, deleted=False)), "status": "restored"}


@app.get("/api/reviews")
def review_list(status: str = "pending_review", limit: int = 100):
    return _business_call(lambda store: ReviewService(store).list_reviews(status, limit))


@app.get("/api/reviews/{review_id}")
def review_detail(review_id: str):
    return _business_call(lambda store: ReviewService(store).get_review(review_id))


@app.get("/api/reviews/{review_id}/history")
def review_history(review_id: str, include_snapshot: bool = False):
    return _business_call(lambda store: ReviewService(store).history(review_id, include_snapshot))


@app.post("/api/reviews/{review_id}/save")
def review_save(review_id: str, payload: ReviewInput):
    return _business_call(lambda store: ReviewService(store).change(review_id, "save", payload.structured, payload.note))


@app.post("/api/reviews/{review_id}/approve")
def review_approve(review_id: str, payload: ReviewInput):
    return _business_call(lambda store: ReviewService(store).change(review_id, "approve", payload.structured, payload.note))


@app.post("/api/reviews/{review_id}/reject")
def review_reject(review_id: str, payload: ReviewInput):
    return _business_call(lambda store: ReviewService(store).change(review_id, "reject", note=payload.note))


@app.post("/api/reviews/{review_id}/resume")
def review_resume(review_id: str):
    return _business_call(lambda store: ReviewService(store).resume_review(review_id))


@app.get("/api/recipes/{recipe_id}/process")
def process(recipe_id: str) -> dict[str, Any]:
    store = _store()
    try:
        _, proc = _refs(store, recipe_id)
        if proc is None: raise HTTPException(404, "standard process not found")
        return {**proc.payload, "metadata": proc.provenance.metadata}
    finally: store.repository.close()


@app.post("/api/recipes/{recipe_id}/process")
def ensure_process(recipe_id: str) -> dict[str, Any]:
    store = _store()
    try:
        _refs(store, recipe_id)
        return store.ensure_process(recipe_id)
    finally:
        store.repository.close()


@app.get("/api/recipes/{recipe_id}/assets")
def asset_versions(recipe_id: str) -> dict[str, Any]:
    store = _store()
    try:
        _refs(store, recipe_id)
        versions = store.asset_versions(recipe_id)
        for version in versions:
            device_id = version.get("natural_keys", {}).get("device_id")
            if device_id and device_id != "structured_graph":
                version["display_name"] = display_name(device_id)
        return {"versions": versions}
    finally:
        store.repository.close()


@app.post("/api/recipes/{recipe_id}/execution")
def execution(recipe_id: str, payload: ExecutionInput) -> dict[str, Any]:
    store = _store()
    try:
        recipe_env, proc = _refs(store, recipe_id)
        if proc is None: raise HTTPException(409, "standard process is missing")
        if store.check(recipe_id).status != "HIT":
            raise HTTPException(409, "standard process is stale; regeneration is required")
        ref = AssetRef("recipe", recipe_env.asset_id, recipe_env.revision.revision, recipe_env.revision.content_hash, recipe_env.revision.semantic_fingerprint)
        decision = build_execution(store, proc.payload, recipe_ref=ref, device_id=payload.device_id, device_spec=payload.device_spec)
        from urllib.parse import quote
        artifact = decision.payload or {}
        content = artifact.get("payload", artifact)
        return {"status": decision.status, "recipe_id": recipe_id, "device_id": payload.device_id, "display_name": display_name(payload.device_id), "artifact": artifact,
                "asset_id": decision.artifact.asset_id if decision.artifact else None, "reason": decision.reason,
                "requires_review": bool(review_info(content)), "artifact_revision": decision.artifact.revision,
                "dispatched": False, "url": f"/api/assets/artifact/{quote(decision.artifact.asset_id, safe='')}" if decision.artifact else None}
    except ValueError as exc: raise HTTPException(400, str(exc)) from exc
    finally: store.repository.close()


def _legacy_graph_response(recipe_id: str, *, svg: bool):
    store = _store()
    try:
        result = recipe_graph_json(store, recipe_id, for_render=svg)
        document = result["document"]
        if svg:
            return {"recipe_id": recipe_id, "name": document["dish"]["name"],
                    "svg": render_layered_svg(document, historical=True),
                    "source": result["source"], "source_path": result["source_path"], "warnings": result["warnings"],
                    "profile": result["profile"], "tolerances": result["tolerances"], "graph_asset": result['graph_asset']}
        filename = quote(recipe_id + "_graph.json", safe="")
        return Response(serialize_legacy_graph_json(document), media_type="application/json; charset=utf-8",
                        headers={"Content-Disposition": f"attachment; filename=\"graph.json\"; filename*=UTF-8''{filename}"})
    except KeyError:
        raise HTTPException(404, {"code": "recipe_missing", "message": "未找到该菜谱"})
    except GraphJSONError as exc:
        raise HTTPException(409, {"code": exc.code, "message": exc.message, "errors": exc.errors})
    except ValueError:
        raise HTTPException(409, {"code": "graph_json_invalid", "message": "图谱未通过旧版分层图校验"})
    except Exception:
        raise HTTPException(500, {"code": "graph_render_failed", "message": "图谱读取或渲染失败，请稍后重试"})
    finally:
        store.repository.close()


@app.get("/api/recipes/{recipe_id}/graph/layered")
def graph_layered(recipe_id: str):
    return _legacy_graph_response(recipe_id, svg=True)


@app.post('/api/recipes/{recipe_id}/graph/generate')
def generate_graph_file(recipe_id: str):
    store = _store()
    try:
        with store.repository.atomic():
            recipe = store.repository.latest_for_recipe(recipe_id)['recipe']
            if recipe is None:
                raise HTTPException(404, {'code': 'recipe_missing', 'message': '未找到该菜谱'})
            if recipe.revision.status == 'legacy':
                return dict(status='LEGACY', recipe_id=recipe_id, asset_id=None, revision=None, created=False,
                            message='历史菜谱沿用历史图谱，不重新生成')
            if recipe.revision.status != 'valid':
                raise HTTPException(409, {'code': 'graph_json_invalid', 'message': '菜谱当前状态不允许生成图谱', 'errors': []})
            ref, created = ensure_graph_file(store.repository, recipe)
            info = compatibility(store.repository.get('artifact', ref.asset_id, ref.revision).payload) if created else {}
            return dict(status='MISS' if created else 'HIT', recipe_id=recipe_id, asset_id=ref.asset_id,
                        revision=ref.revision, created=created, message='图谱文件已生成并保存' if created else '已复用图谱文件', **info)
    except GraphFileError as exc:
        raise HTTPException(409, {'code': 'graph_json_invalid', 'message': str(exc), 'errors': exc.errors}) from exc
    finally:
        store.repository.close()


@app.get("/api/recipes/{recipe_id}/graph.json")
def graph_json_download(recipe_id: str):
    return _legacy_graph_response(recipe_id, svg=False)


@app.get("/api/recipes/{recipe_id}/graph")
def graph(recipe_id: str) -> dict[str, Any]:
    store = _store()
    try:
        _refs(store, recipe_id)
        try: return query_recipe(store, recipe_id)
        except KeyError: return project_recipe(store, recipe_id)
    finally: store.repository.close()


@app.post("/api/recipes/{recipe_id}/graph/project")
def graph_project(recipe_id: str) -> dict[str, Any]:
    store = _store()
    try: _refs(store, recipe_id); return project_recipe(store, recipe_id)
    finally: store.repository.close()


@app.get("/api/graph/find")
def graph_find(label: str, name: str) -> dict[str, Any]:
    store = _store()
    try: return {"label": label, "name": name, "recipes": find_recipes(store, label, name)}
    finally: store.repository.close()


@app.get("/api/recipes/{recipe_id}")
def recipe(recipe_id: str) -> dict[str, Any]:
    return _business_call(lambda store: RecipeService(store).detail(recipe_id))


def _compile_job(payload, progress, refined_saved=None):
    store = _store()
    try:
        return RecipeService(store).compile_result(raw_content=payload.raw_content, input_type=payload.input_type,
                                                   source_name=payload.source_name, target_recipe_id=payload.target_recipe_id,
                                                   edit_layer=payload.edit_layer, refined=payload.refined, progress=progress, refined_saved=refined_saved)
    finally:
        store.repository.close()


def _run_job(job_id: str, payload: RecipeInput) -> None:
    slot_transferred = False
    def progress(stage: str, value: float) -> None:
        with _jobs_lock: _jobs[job_id]["events"].append({"event": "progress", "stage": stage, "progress": value})
    def refined_saved(recipe_id, revision):
        with _jobs_lock:
            _jobs[job_id]['events'].append({'event': 'refined_saved', 'recipe_id': recipe_id, 'refined_revision': revision})
    try:
        with _jobs_lock: _jobs[job_id].update(status="running", events=[{"event": "start"}])
        timeout = float(load_all()["app"].get("future_limits", {}).get("recipe_timeout_seconds", 600))
        executor = ThreadPoolExecutor(max_workers=1)
        future = executor.submit(_compile_job, payload, progress, refined_saved)
        try:
            result, raw_content = future.result(timeout=timeout)
        except FutureTimeout:
            future.cancel()
            future.add_done_callback(lambda _: _job_slots.release())
            slot_transferred = True
            raise TimeoutError(f"recipe compilation exceeded {int(timeout)} seconds")
        finally:
            executor.shutdown(wait=False, cancel_futures=True)
        output = _business_call(lambda store: RecipeService(store).persist_compile_result(
            result, raw_content=raw_content, input_type=payload.input_type, source_name=payload.source_name,
            target_recipe_id=payload.target_recipe_id, edit_layer=payload.edit_layer))
        with _jobs_lock: _jobs[job_id].update(status="complete", result=output); _jobs[job_id]["events"].append({"event": "complete", "result": output})
    except Exception as exc:
        message = str(exc) if isinstance(exc, RecipeOperationError) else exc.detail.get("message", "业务状态不允许此操作") if isinstance(exc, HTTPException) and isinstance(exc.detail, dict) else "任务处理异常，请重试"
        with _jobs_lock: _jobs[job_id].update(status="failed", error=message); _jobs[job_id]["events"].append({"event": "error", "message": message})
    finally:
        if not slot_transferred:
            _job_slots.release()


def _save_raw_job(payload):
    from cook_data_core.refinement import save_raw
    def save(store):
        env = save_raw(store.repository, payload.raw_content, recipe_id=payload.target_recipe_id,
                       input_type=payload.input_type, name=payload.source_name, generator='expert-upload')
        return {"status": "ok", "recipe_id": env.natural_keys['recipe_id'], "revision": env.revision.revision,
                "refinement_status": "pending", "message": "Raw recipe saved; refinement queued"}
    result = _business_call(save)
    job_id = uuid.uuid4().hex
    with _jobs_lock:
        _jobs[job_id] = {"status": "complete", "result": result, "events": [{"event": "complete", "result": result}]}
    return {"job_id": job_id, "status": "complete", "result": result}


@app.post("/api/jobs", status_code=202)
def submit_job(payload: RecipeInput) -> dict[str, Any]:
    if payload.edit_layer == "raw":
        return _save_raw_job(payload)
    if payload.target_recipe_id:
        _business_call(lambda store: RecipeService(store).envelope(payload.target_recipe_id, writable=True))
    if not _job_slots.acquire(blocking=False):
        raise HTTPException(429, "任务并发数已达上限，请稍后重试")
    job_id = uuid.uuid4().hex
    with _jobs_lock: _jobs[job_id] = {"status": "queued", "events": []}
    threading.Thread(target=_run_job, args=(job_id, payload), daemon=True).start()
    return {"job_id": job_id, "status": "queued"}


@app.get("/api/jobs/{job_id}")
def job(job_id: str) -> dict[str, Any]:
    with _jobs_lock: value = _jobs.get(job_id)
    if value is None: raise HTTPException(404, "job not found")
    return {k: v for k, v in value.items() if k != "events"}


@app.get("/api/jobs/{job_id}/events")
async def job_events(job_id: str) -> StreamingResponse:
    if job_id not in _jobs: raise HTTPException(404, "job not found")
    async def stream():
        sent = 0
        while True:
            with _jobs_lock:
                value = _jobs.get(job_id, {}); events = value.get("events", [])[sent:]; status = value.get("status")
                total = len(value.get("events", []))
            for event in events:
                sent += 1; yield f"event: {event['event']}\ndata: {json.dumps(event, ensure_ascii=False)}\n\n"
            if status in {"complete", "failed"} and sent >= total: break
            await asyncio.sleep(0.15)
    return StreamingResponse(stream(), media_type="text/event-stream")


@app.get("/", include_in_schema=False)
def index():
    path = ROOT / "frontend" / "dist" / "index.html"
    return FileResponse(path) if path.exists() else {"name": "Cooking V2", "message": "Run frontend dev server"}


from cook_data_core.refinement_api import router as refinement_router
app.include_router(refinement_router(lambda: _store().repository))


def main() -> None:
    import uvicorn
    uvicorn.run("apps.api.main:app", host="127.0.0.1", port=8003, reload=False)


if __name__ == "__main__": main()
