"""Local preparation ledger. No device transport."""
from cook_data_core.devices import BY_ID, display_name
import json
from datetime import datetime, timezone
from uuid import uuid4

from cooking.devices.service import build_execution
from cooking.scope import RECIPE_IDS


class TaskError(Exception):
    def __init__(self, message, status=409):
        super().__init__(message)
        self.status = status


def now():
    return datetime.now(timezone.utc).isoformat()


def review_info(body):
    audit = body.get("audit", {})
    warnings = list(body.get("execution", body).get("warnings", []))
    warnings.extend(a.get("detail", str(a)) if isinstance(a, dict) else str(a)
                    for a in audit.get("anomalies", []))
    warnings.extend(f"{s['step_id']} 需人工确认" for s in body.get("cooking_workflow", []) if s.get("requires_confirmation"))
    if not warnings and audit.get("verdict") == "needs_human":
        warnings.append("审计要求人工核对")
    return list(dict.fromkeys(warnings))


class Tasks:
    def __init__(self, store):
        self.store = store
        self.repo = store.repository
        self.db = self.repo.connection

    def _row(self, tid):
        row = self.db.execute("SELECT * FROM execution_tasks WHERE task_id=?", (tid,)).fetchone()
        if not row:
            raise TaskError("任务不存在", 404)
        return dict(row)

    def _event(self, tid, kind, payload):
        stamp = now()
        self.db.execute("UPDATE execution_tasks SET updated_at=? WHERE task_id=?", (stamp, tid))
        self.db.execute("INSERT INTO execution_task_events(task_id,event_type,payload_json,created_at) VALUES(?,?,?,?)",
                        (tid, kind, json.dumps(payload, ensure_ascii=False), stamp))

    def _asset(self, kind, aid, rev, rid, device=None):
        try:
            env = self.repo.get(kind, aid, rev)
        except (KeyError, FileNotFoundError):
            raise TaskError("找不到指定版本，请先生成工艺文件") from None
        if (env.revision.status != "valid" or env.natural_keys.get("recipe_id") != rid
                or device and env.natural_keys.get("device_id") != device):
            raise TaskError("资产无效或与菜谱、设备不匹配")
        return env

    def create_task(self, recipe_id, device_id, process_asset_id=None, process_revision=None):
        if recipe_id not in RECIPE_IDS:
            recipe = self.repo.latest_for_recipe(recipe_id)['recipe']
            deleted = self.db.execute('SELECT deleted_at FROM recipe_metadata WHERE recipe_id=?', (recipe_id,)).fetchone()
            if recipe is None or recipe.revision.status != 'valid' or (deleted and deleted[0]):
                raise TaskError("菜谱不在允许范围内", 403)
        if device_id not in BY_ID:
            raise TaskError("未登记该设备适配器", 422)
        with self.repo.atomic():
            if process_asset_id is None:
                cur = self.repo.latest_for_recipe(recipe_id)["process"]
                if not cur:
                    raise TaskError("请先生成标准工艺")
                process_asset_id = cur.asset_id
            if process_revision is None:
                process_revision = self.db.execute("SELECT max(revision) FROM revisions WHERE asset_id=? AND status='valid'",
                                                   (process_asset_id,)).fetchone()[0]
            proc = self._asset("process", process_asset_id, process_revision, recipe_id)
            tid, stamp = uuid4().hex, now()
            self.db.execute("""INSERT INTO execution_tasks(task_id,recipe_id,device_id,process_asset_id,process_revision,
                status,created_at,updated_at) VALUES(?,?,?,?,?,'prepared',?,?)""",
                (tid, recipe_id, device_id, proc.asset_id, proc.revision.revision, stamp, stamp))
            self._event(tid, "created", {"process_asset_id": proc.asset_id, "process_revision": proc.revision.revision})
            return self.get_task(tid)

    def _artifact(self, t, aid, rev):
        if not aid:
            raise TaskError("请先关联执行文件")
        env = self._asset("artifact", aid, rev, t["recipe_id"], t["device_id"])
        sources = [s for s in env.provenance.inputs if s.asset_kind == "process"]
        if sources and not any((s.asset_id, s.revision) == (t["process_asset_id"], t["process_revision"]) for s in sources):
            raise TaskError("执行文件与任务工艺版本不匹配")
        body = env.payload.get("payload", {})
        if t["device_id"] == "openfire_household" and body.get("device_type") != "openfire":
            raise TaskError("执行文件设备类型不匹配")
        if not (body.get("execution", {}).get("calls") if t["device_id"] == "btbu_robot" else body.get("cooking_workflow")):
            raise TaskError("缺少有效执行步骤，请重新生成")
        return env

    def attach_artifact(self, task_id, *, artifact_asset_id=None, artifact_revision=None, generate=False):
        kind = "artifact_loaded"
        if generate:
            t = self._prepared(task_id)
            decision = self.store.check(t["recipe_id"])
            if decision.status != "HIT" or (decision.process.asset_id, decision.process.revision) != (t["process_asset_id"], t["process_revision"]):
                raise TaskError("请使用最新有效标准工艺生成执行文件")
            proc = self.repo.get("process", t["process_asset_id"], t["process_revision"])
            with self.repo.atomic():
                result = build_execution(self.store, proc.payload, recipe_ref=decision.recipe, device_id=t["device_id"])
            artifact_asset_id, artifact_revision = result.artifact.asset_id, result.artifact.revision
            if result.status == "MISS":
                kind = "artifact_generated"
        with self.repo.atomic():
            t = self._prepared(task_id)
            env = self._artifact(t, artifact_asset_id, artifact_revision)
            aid, rev = env.asset_id, env.revision.revision
            if (t["artifact_asset_id"], t["artifact_revision"]) != (aid, rev):
                review = bool(review_info(env.payload["payload"]))
                self.db.execute("""UPDATE execution_tasks SET artifact_asset_id=?,artifact_revision=?,
                    requires_review=?,warnings_acknowledged=0 WHERE task_id=?""", (aid, rev, review, task_id))
                self._event(task_id, kind, {"artifact_asset_id": aid, "artifact_revision": rev, "requires_review": review})
            return self.get_task(task_id)

    def _prepared(self, tid):
        t = self._row(tid)
        if t["status"] != "prepared":
            raise TaskError("仅待准备任务可以进行此操作")
        return t

    def acknowledge(self, task_id):
        return self._confirm(task_id, wait=False)

    def wait_for_device(self, task_id):
        return self._confirm(task_id, wait=True)

    def _confirm(self, tid, wait):
        with self.repo.atomic():
            if wait and self._row(tid)["status"] == "waiting_device":
                return self.get_task(tid)
            t = self._prepared(tid)
            ref = {k: t[k] for k in ("artifact_asset_id", "artifact_revision")}
            self._artifact(t, *ref.values())
            if wait:
                ack = None
                if t["requires_review"]:
                    if not t["warnings_acknowledged"]:
                        raise TaskError("请先确认人工核对")
                    ack = self.db.execute("""SELECT event_id FROM execution_task_events WHERE task_id=?
                        AND event_type='warnings_acknowledged' ORDER BY event_id DESC LIMIT 1""", (tid,)).fetchone()[0]
                self.db.execute("UPDATE execution_tasks SET status='waiting_device' WHERE task_id=?", (tid,))
                self._event(tid, "waiting_device_declared", {**ref, "ack_event_id": ack})
            elif not t["requires_review"]:
                raise TaskError("当前文件无需核对")
            elif not t["warnings_acknowledged"]:
                self.db.execute("UPDATE execution_tasks SET warnings_acknowledged=1 WHERE task_id=?", (tid,))
                self._event(tid, "warnings_acknowledged", ref)
            return self.get_task(tid)

    def cancel(self, task_id):
        with self.repo.atomic():
            if self._row(task_id)["status"] != "cancelled":
                self.db.execute("UPDATE execution_tasks SET status='cancelled' WHERE task_id=?", (task_id,))
                self._event(task_id, "cancelled", {})
            return self.get_task(task_id)

    def get_task(self, task_id):
        t = self._row(task_id)
        events = []
        for row in self.db.execute("SELECT * FROM execution_task_events WHERE task_id=? ORDER BY event_id", (task_id,)):
            event = dict(row)
            event["payload"] = json.loads(event.pop("payload_json"))
            events.append(event)
        ref, body = None, {}
        if t["artifact_asset_id"]:
            ref = {"asset_id": t["artifact_asset_id"], "revision": t["artifact_revision"]}
            env = self.repo.get("artifact", ref["asset_id"], ref["revision"])
            body = env.payload["payload"]
            ref["status"] = env.revision.status
        return dict(t, display_name=display_name(t["device_id"]), events=events, artifact_ref=ref, warnings=review_info(body),
                    dispatch_available=False, device_connected=False)

    def list_tasks(self):
        return [self.get_task(row[0]) for row in self.db.execute("SELECT task_id FROM execution_tasks ORDER BY created_at DESC")]
