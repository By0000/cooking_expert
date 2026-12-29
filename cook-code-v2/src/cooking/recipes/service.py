from __future__ import annotations

from dataclasses import asdict, replace
from datetime import datetime, timezone
import copy
import json
from pathlib import Path

from cooking.compiler import pipeline
from cooking.cdm.canonical import canonical_from_dict
from cooking.infra.canonical import content_hash
from cooking.infra.asset_store import AssetStore, DuplicateRecipeConflict
from .refined_store import save_refined_snapshot, latest_refined


class RecipeOperationError(ValueError):
    def __init__(self, code: str, message: str):
        self.code = code
        super().__init__(message)


def now():
    return datetime.now(timezone.utc).isoformat()


def encode(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False)


class RecipeService:
    def __init__(self, store: AssetStore):
        self.store, self.repo = store, store.repository
        self.db = self.repo.connection

    def envelope(self, recipe_id, *, writable=False):
        env = self.repo.latest_for_recipe(recipe_id)["recipe"]
        if env is None:
            raise KeyError("菜谱不存在")
        if writable and self.metadata(recipe_id, env)["deleted"]:
            raise RecipeOperationError("recipe_deleted", "已删除菜谱需要先恢复")
        return env

    def metadata(self, recipe_id, env=None):
        row = self.db.execute("SELECT * FROM recipe_metadata WHERE recipe_id=?", (recipe_id,)).fetchone()
        if row:
            return {"category": row["category"], "tags": json.loads(row["tags_json"]),
                    "deleted": bool(row["deleted_at"]), "deleted_at": row["deleted_at"], "updated_at": row["updated_at"]}
        env = env or self.envelope(recipe_id)
        raw, canonical = env.payload.get("raw"), env.payload.get("canonical") or {}
        category = raw.get("category", "") if isinstance(raw, dict) else ""
        category = category or next((t["value"] for t in canonical.get("tags", []) if t.get("dimension") == "菜系"), "")
        return {"category": category, "tags": [], "deleted": False, "deleted_at": None,
                "updated_at": env.revision.created_at.isoformat()}

    def list_recipes(self, q="", category="", tag="", asset_state="", freshness="", include_deleted=False):
        from cook_data_core.refinement import scope_ids, status
        scope = scope_ids(self.repo)
        result = []
        for row in self.store.list_recipes(q):
            if row['recipe_id'] not in scope:
                continue
            env = self.envelope(row["recipe_id"])
            if env.payload.get('raw') is None:
                continue
            meta = self.metadata(row["recipe_id"], env)
            layers = self.store.get_layers(row["recipe_id"])
            lifecycle = "deleted" if meta["deleted"] else env.revision.status
            fresh = "current" if row["status"] == "HIT" else "unverified" if row["status"] == "legacy" else "stale"
            canonical_tags = (layers["canonical"] or {}).get("tags", [])
            if meta["deleted"] and not include_deleted:
                continue
            if category and meta["category"] != category or asset_state and lifecycle != asset_state or freshness and fresh != freshness:
                continue
            if tag and tag not in meta["tags"] and tag not in [t.get("value") for t in canonical_tags]:
                continue
            result.append({**row, **meta, **status(self.repo, env), "asset_state": lifecycle, "freshness": fresh,
                           "canonical_tags": canonical_tags, "revision": env.revision.revision,
                           "layers": {k: v is not None for k, v in layers.items()}})
        return result

    def detail(self, recipe_id):
        env = self.envelope(recipe_id)
        layers = self.store.get_layers(recipe_id)
        meta = self.metadata(recipe_id, env)
        pending = self.db.execute("SELECT review_id,status FROM reviews WHERE recipe_id=? AND status IN ('pending_review','resolved','resume_failed') ORDER BY updated_at DESC", (recipe_id,)).fetchall()
        snapshot = latest_refined(self.repo, recipe_id)
        return {"recipe_id": recipe_id, "name": env.payload["name"], "status": self.store.check(recipe_id).status,
                "refined_snapshot": {"revision": snapshot['revision'], "created_at": snapshot['created_at']} if snapshot else None,
                "asset_state": "deleted" if meta["deleted"] else env.revision.status,
                "freshness": "current" if self.store.check(recipe_id).status == "HIT" else "unverified" if env.revision.status == "legacy" else "stale",
                "layers": layers, "metadata": meta, "deleted": meta["deleted"], "latest_revision": env.revision.revision,
                "available_layers": {k: v is not None for k, v in layers.items()},
                "editable": {"raw": not meta["deleted"] and recipe_id.startswith("dish_"), "refined": not meta["deleted"] and recipe_id.startswith("dish_") and bool(layers["refined"]) and self.refine_provenance(layers) is not None},
                "reviews": [dict(r) for r in pending]}

    def update_metadata(self, recipe_id, *, category=None, tags=None, deleted=None, reason=""):
        env = self.envelope(recipe_id, writable=deleted is None)
        old = self.metadata(recipe_id, env)
        category = old["category"] if category is None else category.strip()
        tags = old["tags"] if tags is None else list(dict.fromkeys(t.strip() for t in tags if t.strip()))
        if len(category) > 100 or len(tags) > 30 or any(len(t) > 100 for t in tags):
            raise RecipeOperationError("invalid_metadata", "分类或标签超出长度限制")
        timestamp = now()
        deleted_at = old["deleted_at"] if deleted is None else (old["deleted_at"] or timestamp) if deleted else None
        with self.repo.atomic():
            self.db.execute("INSERT INTO recipe_metadata VALUES(?,?,?,?,?,?,?) ON CONFLICT(recipe_id) DO UPDATE SET category=excluded.category,tags_json=excluded.tags_json,deleted_at=excluded.deleted_at,deleted_reason=excluded.deleted_reason,updated_at=excluded.updated_at",
                            (recipe_id, category, encode(tags), deleted_at, reason, timestamp, timestamp))
            if deleted:
                from cook_data_core.refinement import cancel_for_recipe
                cancel_for_recipe(self.repo, recipe_id)
        return {"recipe_id": recipe_id, **self.metadata(recipe_id, env)}

    @staticmethod
    def refine_provenance(layers):
        refined = layers.get("refined")
        if not refined:
            return None
        value = copy.deepcopy(refined.get("_source_provenance") or (layers.get("canonical") or {}).get("provenance"))
        if not value:
            return None
        value["stages"] = [stage for stage in value.get("stages", []) if stage["stage"] in {"adapt", "standardize", "refine"}]
        if not any(s["stage"] == "refine" for s in value["stages"]):
            return None
        return pipeline._provenance_from_dict(value)

    def refined_input(self, recipe_id, patch):
        self.envelope(recipe_id, writable=True)
        layers = self.store.get_layers(recipe_id)
        if not layers["refined"]:
            raise RecipeOperationError("refined_missing", "没有历史细化层，请先编辑原始菜谱并编译")
        provenance = self.refine_provenance(layers)
        if provenance is None:
            raise RecipeOperationError("refined_provenance_missing", "细化阶段来源记录缺失，不能恢复结构化阶段")
        if not isinstance(patch, dict) or set(patch) - {"name", "ingredients", "steps"}:
            raise RecipeOperationError("invalid_refined", "只能编辑菜名、食材和步骤")
        result = {**copy.deepcopy(layers["refined"]), **patch, "dish_id": recipe_id}
        result["_source_provenance"] = asdict(provenance)
        return result, layers["raw"], provenance

    def compile(self, *, raw_content=None, input_type="structured_json", source_name="", target_recipe_id=None,
                edit_layer="raw", refined=None, progress=None, refined_saved=None):
        result, raw_content = self.compile_result(raw_content=raw_content, input_type=input_type, source_name=source_name,
                                                  target_recipe_id=target_recipe_id, edit_layer=edit_layer, refined=refined, progress=progress, refined_saved=refined_saved)
        return self.persist_compile_result(result, raw_content=raw_content, input_type=input_type, source_name=source_name,
                                           target_recipe_id=target_recipe_id, edit_layer=edit_layer)

    def refine_and_compile(self, **kwargs):
        return self.compile(**kwargs)

    def compile_result(self, *, raw_content=None, input_type="structured_json", source_name="", target_recipe_id=None,
                       edit_layer="raw", refined=None, progress=None, refined_saved=None):
        if len(encode(raw_content if edit_layer == "raw" else refined).encode("utf-8")) > 2 * 1024 * 1024:
            raise RecipeOperationError("input_too_large", "每份菜谱内容最多两兆")
        source_name = Path(source_name.replace("\\", "/")).name[:200] if source_name else ""
        if target_recipe_id:
            self.envelope(target_recipe_id, writable=True)
            if not target_recipe_id.startswith("dish_"):
                raise RecipeOperationError("legacy_id_incompatible", "历史编号不符合当前标准菜谱契约，请保留历史记录并以新菜谱导入")
        if edit_layer == "refined":
            value, raw_content, provenance = self.refined_input(target_recipe_id, refined)
            result = pipeline.run_from_refined(value, provenance=provenance, on_progress=progress)
        else:
            if target_recipe_id is None:
                # Exact source reuse happens before any model request. Changed input
                # still follows compilation and the existing duplicate-conflict policy.
                source_hash = content_hash(raw_content)
                for row in self.store.list_recipes(include_legacy=False):
                    if row["status"] != "HIT":
                        continue
                    layers = self.store.get_layers(row["recipe_id"])
                    if layers["canonical"].get("provenance", {}).get("source_hash") == source_hash and content_hash(layers["raw"]) == source_hash:
                        return pipeline.CompileResult("ok", "complete", canonical=canonical_from_dict(layers["canonical"]),
                                                      refined=layers["refined"], standard_process=layers["process"]), raw_content
            prepared = pipeline.prepare_refined_recipe(raw_content=raw_content, input_type=input_type,
                                                       recipe_id=target_recipe_id, source_ref=source_name, on_progress=progress)
            value, provenance = prepared['recipe'], prepared['provenance']
            if target_recipe_id and value['dish_id'] != target_recipe_id:
                raise RecipeOperationError('recipe_id_mismatch', '精细化结果与目标菜谱编号不一致')
            snapshot = save_refined_snapshot(self.repo, value['dish_id'], value, provenance, provenance['source_hash'])
            if refined_saved:
                refined_saved(value['dish_id'], snapshot['revision'])
            try:
                result = pipeline.run_from_refined(value, provenance=pipeline._provenance_from_dict(provenance), on_progress=progress)
            except Exception as exc:
                result = pipeline.CompileResult('failed', 'structure', failure={'error_type': type(exc).__name__, 'error_message': '图谱阶段失败，精细化快照已保留'})
            result = replace(result, refined_revision=snapshot['revision'])
        return result, raw_content

    def save_compiled_result(self, result, *, raw_content, target_recipe_id=None):
        if target_recipe_id:
            self.envelope(target_recipe_id, writable=True)
            if result.canonical.recipe_id != target_recipe_id:
                raise RecipeOperationError("recipe_id_mismatch", "恢复结果与目标菜谱编号不一致")
        else:
            for row in self.store.list_recipes(include_legacy=False):
                if row["name"].strip().casefold() == result.canonical.name.strip().casefold() and self.metadata(row["recipe_id"])["deleted"]:
                    raise RecipeOperationError("recipe_deleted", "同名菜谱已在回收站，请先恢复后编辑")
        decision = self.store.save_compile_result(result, raw_content=raw_content, refined=result.refined,
                                                  conflict="append" if target_recipe_id else "reject")
        return {"status": decision.status, "recipe_id": decision.recipe_id, "revision": decision.recipe.revision,
                "process_revision": decision.process.revision, "url": f"/api/recipes/{decision.recipe_id}", "reason": decision.reason}

    def persist_compile_result(self, result, *, raw_content, input_type="structured_json", source_name="", target_recipe_id=None, edit_layer="raw"):
        output = self._persist_compile_result(result, raw_content=raw_content, input_type=input_type, source_name=source_name,
                                              target_recipe_id=target_recipe_id, edit_layer=edit_layer)
        if result.refined_revision is not None:
            output['refined_revision'] = result.refined_revision
        return output

    def _persist_compile_result(self, result, *, raw_content, input_type="structured_json", source_name="", target_recipe_id=None, edit_layer="raw"):
        from cooking.reviews.service import ReviewService
        source_name = Path(source_name.replace("\\", "/")).name[:200] if source_name else ""
        with self.repo.atomic():
            if target_recipe_id:
                self.envelope(target_recipe_id, writable=True)
            if result.status == "pending_review":
                review = ReviewService(self.store).create_from_compile(result, raw_content=raw_content, input_type=input_type,
                                                                      source_name=source_name, target_recipe_id=target_recipe_id, edit_layer=edit_layer)
                return {"status": "pending_review", "stage": result.stage, "review_id": review["review_id"], "issues": review["issues"]}
            if result.status != "ok":
                return {"status": result.status, "stage": result.stage, "failure": pipeline._redact(result.failure)}
            try:
                return self.save_compiled_result(result, raw_content=raw_content, target_recipe_id=target_recipe_id)
            except DuplicateRecipeConflict as exc:
                return {"status": "duplicate_conflict", "recipe_id": exc.recipe_id,
                        "existing_revision": exc.existing_revision, "message": str(exc)}
