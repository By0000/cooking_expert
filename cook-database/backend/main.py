from __future__ import annotations

from cook_data_core.devices import device_response
import json
import copy
import os
import threading
import tomllib
import uuid
from dataclasses import asdict
from pathlib import Path
from typing import Any
from urllib.parse import quote, unquote

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from cook_data_core import SQLiteAssetRepository, KnowledgeBaseService, KBError
from cook_data_core.models import Provenance, ProvenanceInput
from cook_data_core.registry import RevisionConflict

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DATA = ROOT / "cook-code-v2" / "var" / "graph-demo"
DATA_ROOT = Path(os.environ.get("CKBMS_DATA_ROOT") or os.environ.get("COOKING_DATA_ROOT") or DEFAULT_DATA).expanduser().resolve()
DB = DATA_ROOT / "registry.sqlite3"
BLOBS = DATA_ROOT / "assets"

app = FastAPI(title="CKBMS Management API", version="0.1.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
jobs: dict[str, dict[str, Any]] = {}
jobs_lock = threading.Lock()


class RawInput(BaseModel):
    raw_content: Any = None
    input_type: str = Field(default="structured_json", pattern="^(structured_json|text|markdown)$")
    source_name: str = ""
    target_recipe_id: str | None = None
    refined: dict[str, Any] | None = None


class EditInput(BaseModel):
    base_revision: int
    selector: dict[str, Any] = {}
    changes: dict[str, Any] = {}
    reason: str = ""


class DeleteInput(BaseModel):
    reason: str = ""


def repository() -> SQLiteAssetRepository:
    if not DB.exists():
        raise HTTPException(503, f"共享数据库不存在: {DB}")
    return SQLiteAssetRepository(DB, BLOBS)


def key(layer: str, asset_id: str, revision: int) -> str:
    return quote(f"{layer}|{asset_id}|{revision}", safe="")


def decode(value: str) -> tuple[str, str, int]:
    try:
        layer, asset_id, revision = unquote(value).split("|", 2)
        return layer, asset_id, int(revision)
    except (ValueError, TypeError):
        raise HTTPException(404, "记录标识无效")


def _assets(repo: SQLiteAssetRepository, kind: str) -> list[dict[str, Any]]:
    rows = repo.connection.execute("SELECT asset_id,natural_keys FROM assets WHERE asset_kind=? ORDER BY asset_id", (kind,)).fetchall()
    result = []
    for row in rows:
        try:
            env = repo.get(kind, row["asset_id"])
        except (KeyError, FileNotFoundError):
            continue
        result.append({"env": env, "keys": json.loads(row["natural_keys"])})
    return result


def _summary(layer: str, env: Any, keys: dict[str, Any], archived: bool = False) -> dict[str, Any]:
    rid = keys.get("recipe_id", env.payload.get("recipe_id", ""))
    name = env.payload.get("name") or env.payload.get("recipe_name") or rid
    device = keys.get("device_id", env.payload.get("device_id", ""))
    return {"key": key(layer, env.asset_id, env.revision.revision), "layer": layer, "recipe_id": rid, "name": name,
            "asset_id": env.asset_id, "revision": env.revision.revision, "revision_status": env.revision.status,
            "archived": archived, "device_id": device, "source_status": "known" if env.provenance.inputs else "unknown",
            "actions": ["view", "history"] + ([] if archived else ["edit", "archive"])}


def _list(layer: str, q: str = "", recipe_id: str = "", device_id: str = "", state: str = "current", page: int = 1, page_size: int = 20):
    repo = repository()
    try:
        rows = []
        if layer in {"raw", "refined"}:
            for item in _assets(repo, "recipe"):
                env, keys = item["env"], item["keys"]
                if layer == "refined" and not env.payload.get("refined"): continue
                rows.append(_summary(layer, env, keys))
        elif layer == "process":
            rows = [_summary(layer, item["env"], item["keys"]) for item in _assets(repo, "process")]
        elif layer == "device":
            for item in _assets(repo, "artifact"):
                did = item["keys"].get("device_id")
                if did and did != "structured_graph": rows.append(_summary(layer, item["env"], item["keys"]))
        else: raise HTTPException(422, "layer 无效")
        qv = q.casefold().strip()
        rows = [x for x in rows if (not recipe_id or x["recipe_id"] == recipe_id) and (not device_id or x["device_id"] == device_id)
                and (not qv or qv in f'{x["name"]} {x["recipe_id"]} {x["asset_id"]}'.casefold())]
        rows.sort(key=lambda x: (x["name"].casefold(), x["recipe_id"], x["revision"]))
        total = len(rows); start = max(page - 1, 0) * min(max(page_size, 1), 100)
        size = min(max(page_size, 1), 100)
        return {"items": rows[start:start + size], "total": total, "page": page, "page_size": size, "layer": layer}
    finally: repo.close()


def _graph_category(env):
    category = env.natural_keys.get("category") or env.payload.get("category")
    if category in {"graph", "structured_graph"}:
        return category
    if env.natural_keys.get("device_id") == "structured_graph":
        return "structured_graph"
    return None


def _viewable_graph(env):
    if env.natural_keys.get("source_variant") or env.revision.status != "valid":
        return False
    value = env.payload
    if not isinstance(value, dict) or "original_file_base64" in value:
        return False
    while isinstance(value.get("payload"), dict) and "phases" not in value:
        value = value["payload"]
    document = value.get("projection", value)
    if isinstance(document, dict) and isinstance(document.get("nodes"), list):
        nodes = document["nodes"]
        return bool(nodes) and all(isinstance(n, dict) and n.get("label") and n.get("key") for n in nodes) and isinstance(document.get("relationships", []), list)
    if isinstance(value.get("root_function"), dict):
        return bool(value["root_function"].get("function_id"))
    return bool((value.get("dish") or {}).get("dish_id") or value.get("recipe_id")) and isinstance(value.get("phases"), list) and bool(value["phases"]) and isinstance(value.get("abstracts", {}), dict) and isinstance(value.get("steps", {}), dict)


def _graph_list(q: str = "", page: int = 1, page_size: int = 20):
    """Each row is a persisted graph asset, independent of recipe lifecycle."""
    repo = repository()
    try:
        from cook_data_core.refinement import scope_ids
        scope = scope_ids(repo)
        recipes_by_id = {}
        for item in _assets(repo, "recipe"):
            rid = item["keys"].get("recipe_id")
            if rid and rid not in recipes_by_id:
                recipes_by_id[rid] = item["env"].payload.get("name") or rid
        rows = []
        for item in _assets(repo, "artifact"):
            keys = item["keys"]
            env = item["env"]
            category = _graph_category(env)
            if not category or not _viewable_graph(env):
                continue
            rid = keys.get("recipe_id") or env.payload.get("recipe_id") or ""
            if rid not in scope:
                continue
            row = {"recipe_id": rid, "name": env.payload.get("name") or (env.payload.get("dish") or {}).get("name") or recipes_by_id.get(rid, rid) or env.asset_id,
                   "asset_id": env.asset_id, "revision": env.revision.revision,
                   "revision_status": env.revision.status, "graph_category": category,
                   "version_count": len(repo.revisions("artifact", env.asset_id))}
            rows.append(row)
        qv = q.casefold().strip()
        values = [row for row in rows if not qv or qv in f'{row["name"]} {row["recipe_id"]} {row["asset_id"]}'.casefold()]
        values.sort(key=lambda row: (row["name"].casefold(), row["recipe_id"], row["asset_id"]))
        size = min(max(page_size, 1), 100)
        start = max(page - 1, 0) * size
        return {"items": values[start:start + size], "total": len(values), "page": page, "page_size": size}
    finally:
        repo.close()


@app.get("/api/devices")
def devices(q: str = ""):
    return device_response(q)


@app.get("/api/health")
def health():
    repo = repository()
    try:
        identity = repo.connection.execute("SELECT count(*) AS n FROM assets").fetchone()["n"]
        return {"status": "ok", "service": "ckbms-management", "version": app.version,
                "data_root": str(DATA_ROOT), "database_exists": DB.exists(), "asset_count": identity}
    finally: repo.close()


@app.get("/api/kb/records")
def records(layer: str = "raw", q: str = "", recipe_id: str = "", device_id: str = "", state: str = "current", page: int = 1, page_size: int = 20, refinement_state: str = ''):
    repo = repository()
    try: return KnowledgeBaseService(repo).list(layer, q, recipe_id, device_id, state, page, page_size, refinement_state=refinement_state)
    except KBError as exc: raise HTTPException(exc.status_code if hasattr(exc, "status_code") else exc.status, str(exc))
    finally: repo.close()

@app.get("/api/kb/graph-records")
def graph_records(q: str = "", page: int = 1, page_size: int = 20):
    return _graph_list(q, page, page_size)


@app.get("/api/kb/graph-versions")
def graph_versions(asset_id: str):
    repo = repository()
    try:
        env = repo.get("artifact", asset_id)
        if not _graph_category(env) or not _viewable_graph(env):
            raise HTTPException(404, "图谱资产不存在")
        versions = []
        for ref in reversed(repo.revisions("artifact", asset_id)):
            saved = repo.get("artifact", asset_id, ref.revision)
            category = _graph_category(saved)
            if category and _viewable_graph(saved):
                versions.append({**asdict(ref), "category": category, "status": saved.revision.status})
        return {"sources": versions}
    except (KeyError, FileNotFoundError):
        raise HTTPException(404, "图谱资产不存在")
    finally:
        repo.close()

@app.get("/api/kb/records/{record_key}")
def record(record_key: str):
    repo = repository()
    try: return KnowledgeBaseService(repo).detail(record_key)
    except KBError as exc: raise HTTPException(exc.status, str(exc))
    finally: repo.close()

@app.get("/api/kb/records/{record_key}/impact")
def impact(record_key: str):
    layer, aid, revision = decode(record_key); repo = repository()
    try:
        refs = [dict(x) for x in repo.connection.execute("SELECT * FROM edges WHERE (src_asset_id=? AND src_revision=?) OR (dst_asset_id=? AND dst_revision=?)", (aid, revision, aid, revision))]
        active = [dict(x) for x in repo.connection.execute("SELECT task_id,status,device_id FROM execution_tasks WHERE (process_asset_id=? AND process_revision=?) OR (artifact_asset_id=? AND artifact_revision=?)", (aid, revision, aid, revision))]
        return {"key": record_key, "layer": layer, "references": refs, "active_tasks": active, "archived": bool(repo.connection.execute("SELECT 1 FROM kb_archive WHERE layer=? AND asset_id=? AND revision=?", (layer, aid, revision)).fetchone()), "allowed": not any(x["status"] != "cancelled" for x in active)}
    finally: repo.close()

@app.patch("/api/kb/records/{record_key}")
def edit(record_key: str, body: EditInput):
    repo = repository()
    try:
        layer, aid, revision = KnowledgeBaseService.decode_key(record_key)
        if layer == "raw":
            with repo.atomic():
                current = repo.get("recipe", aid)
                if revision != body.base_revision or current.revision.revision != body.base_revision:
                    raise HTTPException(409, "版本已变化，请重新读取后保存")
                kb = KnowledgeBaseService(repo)
                if kb.detail(record_key)["archived"]:
                    raise HTTPException(409, "记录已删除或归档，请恢复后编辑")
                if set(body.changes) != {"raw_content", "input_type"}:
                    raise HTTPException(422, "只允许修改原始菜谱内容和格式")
                raw, input_type = body.changes["raw_content"], body.changes["input_type"]
                if input_type not in {"text", "markdown", "structured_json"}:
                    raise HTTPException(422, "原文格式无效")
                if input_type == "structured_json":
                    if not isinstance(raw, dict) or not raw:
                        raise HTTPException(422, "结构化菜谱必须是非空 JSON 对象")
                elif not isinstance(raw, str) or not raw.strip():
                    raise HTTPException(422, "请输入菜谱内容")
                if len(json.dumps(raw, ensure_ascii=False, allow_nan=False).encode("utf-8")) > 2 * 1024 * 1024:
                    raise HTTPException(422, "原文超过两兆上限")
                payload = copy.deepcopy(current.payload)
                payload["raw"] = raw
                if isinstance(raw, dict) and isinstance(raw.get("name"), str) and raw["name"].strip():
                    payload["name"] = raw["name"].strip()
                parent = ProvenanceInput("recipe", aid, revision, current.revision.content_hash, current.revision.semantic_fingerprint)
                ref = repo.put("recipe", payload, natural_keys=current.natural_keys,
                               provenance=Provenance("ckbms-raw-editor", "1", inputs=(parent,), metadata={"input_type": input_type, "reason": body.reason}),
                               gen_key=f"ckbms-raw:{uuid.uuid4().hex}", expected_revision=revision,
                               status=current.revision.status, hit_eligible=False)
                kb._event("raw", aid, ref.revision, "edited", body.reason, revision, ref.revision)
                return {"status": "saved", "key": kb.key("raw", aid, ref.revision), "revision": ref.revision}
        return KnowledgeBaseService(repo).edit(record_key, body.base_revision, body.selector, body.changes, body.reason)
    except RevisionConflict: raise HTTPException(409, "版本已变化，请重新读取后保存")
    except (KeyError, FileNotFoundError): raise HTTPException(404, "记录不存在")
    except KBError as exc: raise HTTPException(exc.status, str(exc))
    finally: repo.close()

@app.delete("/api/kb/records/{record_key}")
def archive(record_key: str, base_revision: int, reason: str = ""):
    repo = repository()
    try: return KnowledgeBaseService(repo).archive(record_key, base_revision, reason)
    except KBError as exc: raise HTTPException(exc.status, str(exc))
    finally: repo.close()

@app.post("/api/kb/records/{record_key}/restore")
def restore(record_key: str):
    repo = repository()
    try: return KnowledgeBaseService(repo).restore(record_key)
    except KBError as exc: raise HTTPException(exc.status, str(exc))
    finally: repo.close()

@app.get("/api/kb/graphs/{recipe_id}")
def graphs(recipe_id: str):
    repo = repository()
    try: return KnowledgeBaseService(repo).graphs(recipe_id)
    except KBError as exc: raise HTTPException(exc.status, str(exc))
    finally: repo.close()

@app.get("/api/recipes")
def recipes(q: str = "", category: str = "", tag: str = "", asset_state: str = "", freshness: str = "", include_deleted: bool = False):
    repo = repository()
    try:
        return KnowledgeBaseService(repo).list('raw', q=q, state='all' if include_deleted else 'current', page_size=100)['items']
    finally:
        repo.close()


@app.get("/api/recipes/{recipe_id}")
def recipe(recipe_id: str):
    repo = repository()
    try:
        env = next((x["env"] for x in _assets(repo, "recipe") if x["keys"].get("recipe_id") == recipe_id), None)
        if not env: raise HTTPException(404, "菜谱不存在")
        from cook_data_core.refinement import head, status
        saved = head(repo, recipe_id)
        deleted = repo.connection.execute('SELECT deleted_at FROM recipe_metadata WHERE recipe_id=?', (recipe_id,)).fetchone()
        return {"recipe_id": recipe_id, "name": env.payload.get("name", recipe_id), "raw": env.payload.get("raw"),
                'deleted': bool(deleted and deleted[0]), 'editable': {'raw': not (deleted and deleted[0]), 'refined': bool(saved)},
                'layers': {'raw': env.payload.get('raw'), 'refined': saved['value'] if saved else env.payload.get('refined')},
                "revision": env.revision.revision, **status(repo, env)}
    finally: repo.close()


@app.get("/api/recipes/{recipe_id}/assets")
def asset_versions(recipe_id: str):
    repo = repository()
    try:
        if not repo.find_by_natural_key("recipe", "recipe_id", recipe_id):
            raise HTTPException(404, "菜谱不存在")
        versions = []
        for kind in ("recipe", "process", "artifact"):
            for ref in repo.find_by_natural_key(kind, "recipe_id", recipe_id):
                for version in repo.revisions(kind, ref.asset_id):
                    env = repo.get(kind, ref.asset_id, version.revision)
                    category = env.payload.get("category") or env.natural_keys.get("category")
                    if not category and env.natural_keys.get("device_id") == "structured_graph":
                        category = "structured_graph"
                    versions.append({**asdict(version), "status": env.revision.status,
                                     "category": category or kind, "natural_keys": env.natural_keys})
        return {"versions": versions}
    finally: repo.close()


@app.get("/api/assets/{kind}/{asset_id:path}")
def read_asset(kind: str, asset_id: str, revision: int | None = None):
    if kind not in {"recipe", "process", "artifact", "refined"}:
        raise HTTPException(422, "资产类型无效")
    repo = repository()
    try:
        env = repo.get(kind, asset_id, revision)
        return {"asset_id": env.asset_id, "revision": env.revision.revision, "payload": env.payload}
    except (KeyError, FileNotFoundError):
        raise HTTPException(404, "资产版本不存在")
    finally: repo.close()


def _job_result(payload: RawInput):
    from cook_data_core.refinement import save_raw
    repo = repository()
    try:
        env = save_raw(repo, payload.raw_content, recipe_id=payload.target_recipe_id,
                       input_type=payload.input_type, name=payload.source_name, generator='ckbms-upload')
        return {"status": "ok", "recipe_id": env.natural_keys['recipe_id'], "revision": env.revision.revision,
                "refinement_status": "pending"}
    finally:
        repo.close()


@app.post("/api/jobs", status_code=202)
def create_job(payload: RawInput):
    jid = uuid.uuid4().hex
    try: result = _job_result(payload); status = "complete"
    except Exception as exc: result, status = {"status": "failed", "message": str(exc)}, "failed"
    with jobs_lock: jobs[jid] = {"status": status, "result": result}
    return {"job_id": jid, "status": "complete"}


@app.get("/api/jobs/{job_id}")
def get_job(job_id: str):
    with jobs_lock: value = jobs.get(job_id)
    if not value: raise HTTPException(404, "任务不存在")
    return value


@app.post("/api/recipes/{recipe_id}/raw", status_code=202)
def raw_edit(recipe_id: str, payload: RawInput):
    payload.target_recipe_id = recipe_id; return create_job(payload)


@app.post("/api/recipes/{recipe_id}/refined", status_code=202)
def refined_edit(recipe_id: str, payload: RawInput):
    payload.target_recipe_id = recipe_id; return create_job(payload)


@app.post("/api/recipes/{recipe_id}/soft-delete")
def soft_delete(recipe_id: str, payload: DeleteInput):
    repo = repository()
    try:
        from cook_data_core.refinement import cancel_for_recipe
        cancel_for_recipe(repo, recipe_id)
        repo.connection.execute("INSERT OR REPLACE INTO recipe_metadata(recipe_id,category,tags_json,deleted_at,deleted_reason,created_at,updated_at) VALUES(?,?,?,?,?,?,?)", (recipe_id, "", "[]", __import__('datetime').datetime.now(__import__('datetime').timezone.utc).isoformat(), payload.reason, "", "")); repo.connection.commit(); return {"status": "deleted", "recipe_id": recipe_id}
    finally: repo.close()


@app.post("/api/recipes/{recipe_id}/restore")
def recipe_restore(recipe_id: str):
    repo = repository()
    try:
        repo.connection.execute("UPDATE recipe_metadata SET deleted_at=NULL,deleted_reason='' WHERE recipe_id=?", (recipe_id,)); repo.connection.commit(); return {"status": "restored", "recipe_id": recipe_id}
    finally: repo.close()


from cook_data_core.refinement_api import router as refinement_router
app.include_router(refinement_router(repository))


def main():
    import uvicorn
    uvicorn.run("backend.main:app", host="127.0.0.1", port=int(os.environ.get("CKBMS_BACKEND_PORT", "8004")), reload=False)


if __name__ == "__main__": main()
