from __future__ import annotations

import json
import uuid

from cooking.compiler import pipeline
from cooking.recipes.service import RecipeService, RecipeOperationError, now, encode
from cooking.infra.asset_store import DuplicateRecipeConflict


class ReviewService:
    def __init__(self, store):
        self.store, self.repo = store, store.repository
        self.db = self.repo.connection

    def _event(self, review_id, action, note="", snapshot=None, detail=None):
        self.db.execute("INSERT INTO review_events(review_id,at,action,note,snapshot_json,detail_json) VALUES(?,?,?,?,?,?)",
                        (review_id, now(), action, note, encode(snapshot), encode(detail)))

    def create_from_compile(self, result, *, raw_content, input_type, source_name, target_recipe_id=None, edit_layer="raw"):
        data = pipeline._redact(result.review)
        rid, timestamp = "rv_" + uuid.uuid4().hex, now()
        if target_recipe_id and data["dish_id"] != target_recipe_id:
            raise RecipeOperationError("recipe_id_mismatch", "待审核结果与目标菜谱不一致")
        with self.repo.atomic():
            self.db.execute("INSERT INTO reviews(review_id,recipe_id,target_recipe_id,name,status,input_type,source_name,edit_layer,raw_content_json,refined_json,structured_json,issues_json,provenance_json,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                            (rid, data["dish_id"], target_recipe_id, data["recipe"]["name"], "pending_review", input_type, source_name, edit_layer,
                             encode(raw_content), encode(data["recipe"]), encode(data["structured"]), encode(data["issues"]), encode(data.get("provenance")), timestamp, timestamp))
            self._event(rid, "created", snapshot=data["structured"])
        return self.get_review(rid)

    def get_review(self, review_id):
        row = self.db.execute("SELECT * FROM reviews WHERE review_id=?", (review_id,)).fetchone()
        if row is None:
            raise KeyError("审核任务不存在")
        result = dict(row)
        for key, field in (("recipe", "refined_json"), ("structured", "structured_json"), ("issues", "issues_json"),
                           ("provenance", "provenance_json"), ("raw_content", "raw_content_json")):
            result[key] = json.loads(result.pop(field))
        result["dish_id"] = result["recipe_id"]
        result["resolution"] = {"note": result.pop("resolution_note")}
        return result

    def list_reviews(self, status="pending_review", limit=100):
        if status not in {"all", "pending_review", "resolved", "completed", "rejected", "resume_failed"}:
            raise RecipeOperationError("invalid_status", "审核状态不正确")
        query = "SELECT review_id,recipe_id,target_recipe_id,name,status,json_array_length(issues_json) issue_count,created_at,updated_at,result_recipe_revision,last_error FROM reviews"
        params = []
        if status != "all":
            query += " WHERE status=?"
            params.append(status)
        query += " ORDER BY updated_at DESC LIMIT ?"
        params.append(min(max(limit, 1), 500))
        counts = {r["status"]: r["n"] for r in self.db.execute("SELECT status,count(*) n FROM reviews GROUP BY status")}
        return {"reviews": [dict(r) for r in self.db.execute(query, params)], "counts": counts}

    def history(self, review_id, include_snapshot=False):
        self.get_review(review_id)
        events = []
        for row in self.db.execute("SELECT * FROM review_events WHERE review_id=? ORDER BY event_id", (review_id,)):
            item = dict(row)
            snapshot = json.loads(item.pop("snapshot_json"))
            item["detail"] = json.loads(item.pop("detail_json"))
            if include_snapshot:
                item["snapshot"] = snapshot
            events.append(item)
        return {"review_id": review_id, "events": events}

    def change(self, review_id, action, structured=None, note=""):
        with self.repo.atomic():
            row = self.get_review(review_id)
            allowed = {"pending_review", "resume_failed"} if action == "reject" else {"pending_review"}
            if row["status"] not in allowed:
                raise RecipeOperationError("review_state_conflict", "当前审核状态不允许此操作")
            if action not in {"save", "approve", "reject"}:
                raise ValueError("unsupported review action")
            if structured is not None:
                if not isinstance(structured, dict):
                    raise RecipeOperationError("invalid_structured", "审核内容必须是对象")
                row["structured"] = pipeline._redact(structured)
                self._event(review_id, "edit_saved", note, row["structured"])
            elif action == "save":
                raise RecipeOperationError("invalid_structured", "请提供结构化内容")
            state = {"save": "pending_review", "approve": "resolved", "reject": "rejected"}[action]
            self.db.execute("UPDATE reviews SET structured_json=?,resolution_note=?,status=?,last_error='',updated_at=? WHERE review_id=?",
                            (encode(row["structured"]), note, state, now(), review_id))
            if action != "save":
                self._event(review_id, "approved" if action == "approve" else "rejected", note)
        return self.get_review(review_id)

    def _completed(self, row):
        return {"status": "ok", "review_id": row["review_id"], "recipe_id": row["recipe_id"],
                "revision": row["result_recipe_revision"], "process_revision": row["result_process_revision"],
                "decision_status": "HIT", "url": f"/api/recipes/{row['recipe_id']}"}

    def resume_review(self, review_id):
        try:
            # AssetStore participates in this transaction. A crash cannot commit assets
            # without the completed marker. BEGIN IMMEDIATE serializes concurrent retries.
            with self.repo.atomic():
                row = self.get_review(review_id)
                if row["status"] == "completed":
                    return self._completed(row)
                if row["status"] not in {"resolved", "resume_failed"}:
                    raise RecipeOperationError("review_state_conflict", "请先批准审核任务")
                if row["target_recipe_id"] and row["recipe_id"] != row["target_recipe_id"]:
                    raise RecipeOperationError("recipe_id_mismatch", "审核目标编号不匹配")
                result = pipeline.resume_from_review({**row, "status": "resolved"})
                if result.status == "pending_review":
                    self.db.execute("UPDATE reviews SET status='pending_review',issues_json=?,last_error='',updated_at=? WHERE review_id=?",
                                    (encode(result.diagnostics), now(), review_id))
                    self._event(review_id, "resume_validation_failed", detail=result.diagnostics)
                    return {"status": "pending_review", "review_id": review_id, "issues": result.diagnostics}
                if result.status != "ok":
                    raise RuntimeError("review resume did not succeed")
                output = RecipeService(self.store).save_compiled_result(result, raw_content=row["raw_content"], target_recipe_id=row["target_recipe_id"])
                self.db.execute("UPDATE reviews SET status='completed',recipe_id=?,result_recipe_revision=?,result_process_revision=?,last_error='',updated_at=? WHERE review_id=?",
                                (output["recipe_id"], output["revision"], output["process_revision"], now(), review_id))
                self._event(review_id, "completed", detail=output)
                return {**output, "status": "ok", "decision_status": output["status"], "review_id": review_id}
        except Exception as exc:
            # State misuse must not turn pending/rejected/completed into a retryable task.
            row = self.get_review(review_id)
            if row["status"] in {"resolved", "resume_failed"}:
                with self.repo.atomic():
                    message = str(exc) if isinstance(exc, (RecipeOperationError, DuplicateRecipeConflict)) else "恢复异常，可重试：" + type(exc).__name__
                    self.db.execute("UPDATE reviews SET status='resume_failed',last_error=?,updated_at=? WHERE review_id=?", (message, now(), review_id))
                    self._event(review_id, "resume_failed", note=message)
            raise
