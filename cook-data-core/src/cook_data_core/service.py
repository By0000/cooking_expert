from __future__ import annotations

from .devices import display_name, resolve_device
from datetime import datetime, timezone
import json
from typing import Any
from urllib.parse import quote, unquote
from uuid import uuid4

from .models import Provenance, AssetRef, ProvenanceInput
from functools import wraps
from .registry import RevisionConflict
from .contracts.validator import validate_standard_process
from .editing import edit_device


class KBError(Exception):
    def __init__(self, status: int, message: str, code: str = "kb_error", detail: Any = None):
        super().__init__(message)
        self.status, self.code, self.detail = status, code, detail


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def mutation(method):
    @wraps(method)
    def wrapped(self, *args, **kwargs):
        with self.repo.atomic():
            return method(self, *args, **kwargs)
    return wrapped


class KnowledgeBaseService:
    """Read and mutate existing assets without invoking generation pipelines."""

    LAYERS = {"raw", "refined", "process", "device"}

    def __init__(self, store):
        self.store = store
        self.repo = getattr(store, "repository", store)
    @staticmethod
    def key(layer: str, asset_id: str, revision: int) -> str:
        return quote(f"{layer}|{asset_id}|{revision}", safe="")

    @staticmethod
    def decode_key(key: str) -> tuple[str, str, int]:
        try:
            layer, asset_id, revision = unquote(key).split("|", 2)
            if layer not in KnowledgeBaseService.LAYERS:
                raise ValueError
            return layer, asset_id, int(revision)
        except (ValueError, TypeError):
            raise KBError(404, "知识库记录标识无效", "invalid_key")

    def _archived(self, layer: str, asset_id: str, revision: int) -> bool:
        return self.repo.connection.execute(
            "SELECT 1 FROM kb_archive WHERE layer=? AND asset_id=? AND revision=?", (layer, asset_id, revision)
        ).fetchone() is not None

    def _recipe_rows(self) -> list[dict[str, Any]]:
        from .refinement import scope_ids
        scope = scope_ids(self.repo)
        rows = self.repo.connection.execute("SELECT asset_id,natural_keys FROM assets WHERE asset_kind='recipe' ORDER BY asset_id").fetchall()
        result = []
        for row in rows:
            keys = json.loads(row["natural_keys"])
            if keys.get("source_variant") or keys.get('recipe_id') not in scope:
                continue
            try:
                env = self.repo.get("recipe", row["asset_id"])
            except (KeyError, FileNotFoundError):
                continue
            recipe_id = keys.get("recipe_id", env.payload.get("recipe_id", ""))
            meta = self.repo.connection.execute("SELECT deleted_at,category,tags_json FROM recipe_metadata WHERE recipe_id=?", (recipe_id,)).fetchone()
            result.append({"recipe_id": recipe_id, "asset_id": env.asset_id, "revision": env.revision.revision,
                           "payload": env.payload, "env": env, "deleted": bool(meta and meta["deleted_at"]),
                           "category": (meta["category"] if meta else ""),
                           "tags": json.loads(meta["tags_json"]) if meta else []})
        return result

    def _artifact_rows(self, recipe_id: str | None = None) -> list[tuple[Any, str]]:
        rows = self.repo.connection.execute("SELECT asset_id,natural_keys FROM assets WHERE asset_kind='artifact' ORDER BY asset_id").fetchall()
        result = []
        for row in rows:
            keys = json.loads(row["natural_keys"])
            if keys.get('source_variant'):
                continue
            if recipe_id and keys.get("recipe_id") != recipe_id:
                continue
            if keys.get("device_id") in {None, "structured_graph"} or keys.get("category") == "structured_graph":
                continue
            try:
                env = self.repo.get("artifact", row["asset_id"])
            except (KeyError, FileNotFoundError):
                continue
            result.append((env, keys.get("device_id", env.payload.get("device_id", ""))))
        return result

    def _summary(self, layer: str, env=None, *, recipe=None, device_id: str = "", archived: bool = False) -> dict[str, Any]:
        if layer in {"raw", "refined"}:
            payload = recipe["payload"]
            rid, name, revision, aid = recipe["recipe_id"], payload.get("name", recipe["recipe_id"]), recipe["revision"], recipe["asset_id"]
            has = payload.get(layer) is not None
            if layer == "refined":
                has = has or self.repo.connection.execute("SELECT 1 FROM refined_recipes WHERE recipe_id=?", (rid,)).fetchone() is not None
            if not has:
                return None
            archived = archived or recipe["deleted"] or self._archived(layer, aid, revision)
            actions = ["view", "history"] + ([] if archived else (["edit"] if layer == "raw" else ["edit", "archive"]))
            return {"key": self.key(layer, aid, revision), "layer": layer, "recipe_id": rid, "name": name,
                    "asset_id": aid, "revision": revision, "revision_status": recipe["env"].revision.status, "content_hash": recipe["env"].revision.content_hash,
                    "archived": archived, "device_id": "", "source_status": "known",
                    "actions": actions}
        keys = env.natural_keys
        rid = keys.get("recipe_id", env.payload.get("recipe_id", ""))
        name = env.payload.get("name") or env.payload.get("recipe_name") or rid
        aid = env.asset_id
        source_status = "known" if env.provenance.inputs else "unknown"
        if layer in ('process', 'device'):
            from .refinement import raw_hash
            current_source = self.repo.latest_for_recipe(rid)['recipe']
            process_env = env if layer == 'process' else self.repo.latest_for_recipe(rid)['process']
            if current_source and process_env:
                parents = self.repo.connection.execute("SELECT src_asset_id,src_revision FROM edges WHERE dst_asset_id=? AND dst_revision=? AND edge_kind='recipe_to_process'", (process_env.asset_id, process_env.revision.revision)).fetchall()
                for parent in parents:
                    try:
                        original = self.repo.get('recipe', parent[0], parent[1])
                        if raw_hash(original) != raw_hash(current_source):
                            source_status = 'stale'
                    except (KeyError, FileNotFoundError):
                        source_status = 'unknown'
        if layer == "device":
            device_id = device_id or env.natural_keys.get("device_id") or env.payload.get("device_id", "")
        if layer == "device" and env.provenance.inputs:
            process = self.repo.latest_for_recipe(rid)["process"]
            source_refs = {(item.asset_id, item.revision) for item in env.provenance.inputs if item.asset_kind == "process"}
            if process and source_refs and (process.asset_id, process.revision.revision) not in source_refs:
                source_status = "stale"
        return {"key": self.key(layer, aid, env.revision.revision), "layer": layer, "recipe_id": rid,
                "name": name, "asset_id": aid, "revision": env.revision.revision,
                "revision_status": env.revision.status, "content_hash": env.revision.content_hash, "archived": archived or self._archived(layer, aid, env.revision.revision),
                "device_id": device_id, "display_name": display_name(device_id) if layer == "device" else "", "source_status": source_status,
                "actions": ["view", "history"] + ([] if archived else ["edit", "archive"])}

    def list(self, layer: str, q: str = "", recipe_id: str = "", device_id: str = "", state: str = "current", page: int = 1, page_size: int = 20, refinement_state: str = '') -> dict[str, Any]:
        from .refinement import status, head, scope_ids
        if layer not in self.LAYERS:
            raise KBError(422, "layer 必须是 raw、refined、process 或 device", "invalid_layer")
        page, page_size = max(page, 1), min(max(page_size, 1), 100)
        items = []
        recipes = self._recipe_rows()
        if layer in {"raw", "refined"}:
            for recipe in recipes:
                source = recipe['env']
                info = status(self.repo, source)
                if layer == 'refined':
                    saved = head(self.repo, recipe['recipe_id'])
                    if not saved:
                        candidate = self.repo.connection.execute('SELECT * FROM refinement_links WHERE recipe_id=? ORDER BY revision DESC LIMIT 1', (recipe['recipe_id'],)).fetchone()
                        saved = dict(candidate) if candidate else None
                    if saved:
                        item = self._summary('raw', recipe=recipe)
                        if item:
                            item.update(key=self.key('refined', 'refined:' + recipe['recipe_id'], saved['revision']), layer='refined',
                                        asset_id='refined:' + recipe['recipe_id'], revision=saved['revision'], **info)
                            item.update(refinement_method=saved['method'], refinement_source_revision=saved['source_revision'], refinement_finished_at=saved['created_at'], refinement_revision=saved['revision'])
                            if saved['candidate']:
                                item['revision_status'] = 'candidate'
                            items.append(item)
                        continue
                item = self._summary(layer, recipe=recipe)
                if item: items.append({**item, **info})
        elif layer == "process":
            for recipe in recipes:
                env = self.repo.latest_for_recipe(recipe["recipe_id"])["process"]
                if env:
                    items.append(self._summary(layer, env=env, recipe=recipe))
        else:
            for env, did in self._artifact_rows(recipe_id or None):
                if env.natural_keys.get('source_variant') or env.natural_keys.get('recipe_id') not in scope_ids(self.repo):
                    continue
                items.append(self._summary(layer, env=env, device_id=did))
        qv = q.casefold().strip()
        matched = resolve_device(q) if layer == "device" else None
        device_id = resolve_device(device_id) or device_id
        items = [x for x in items if (not recipe_id or x["recipe_id"] == recipe_id) and (not device_id or x.get("device_id") == device_id)
                 and (not qv or (matched and matched == x.get("device_id")) or qv in f'{x["name"]} {x["recipe_id"]} {x.get("asset_id", "")}'.casefold())
                 and (not refinement_state or x.get('refinement_state') == refinement_state)
                 and (state == "all" or (state == "archived" and x["archived"]) or (state != "archived" and not x["archived"]))]
        items.sort(key=lambda x: (x["name"].casefold(), x["recipe_id"], x["device_id"], x["revision"], x["asset_id"]))
        total = len(items); start = (page - 1) * page_size
        return {"items": items[start:start + page_size], "total": total, "page": page, "page_size": page_size,
                "layer": layer, "available_operations": ["view", "history"] + (["edit", "archive", "restore"] if layer != "raw" else ["edit", "restore"])}

    def detail(self, key: str) -> dict[str, Any]:
        layer, aid, revision = self.decode_key(key)
        if layer == 'refined' and aid.startswith('refined:'):
            from .refinement import scope_ids
            rid = aid[len('refined:'):]
            if rid not in scope_ids(self.repo):
                raise KBError(404, 'not in business scope')
            try:
                env = self.repo.get('refined', aid, revision)
            except KeyError:
                raise KBError(404, 'refined revision does not exist')
            link = self.repo.connection.execute('SELECT * FROM refinement_links WHERE recipe_id=? AND revision=?', (rid, revision)).fetchone()
            history = [{'revision': r.revision, 'status': 'candidate' if self.repo.connection.execute('SELECT candidate FROM refinement_links WHERE recipe_id=? AND revision=?', (rid, r.revision)).fetchone()[0] else 'valid',
                        'key': self.key(layer, aid, r.revision), 'created_at': self.repo.get('refined', aid, r.revision).revision.created_at.isoformat()} for r in self.repo.revisions('refined', aid)]
            return {'summary': {'key': key, 'layer': layer, 'recipe_id': rid, 'asset_id': aid, 'revision': revision,
                                'name': env.payload['name'], 'revision_status': 'candidate' if link['candidate'] else 'valid', 'source_status': 'unverified' if link['method'] == 'recovered_unverified' else 'known', 'archived': False},
                    'payload': env.payload, 'history': history, 'sources': [r.__dict__ for r in env.provenance.inputs],
                    'archived': False, 'editable_fields': ['name', 'ingredients', 'steps'], 'refinement': dict(link),
                    'refinement_head_revision': self.repo.connection.execute('SELECT revision FROM refinement_heads WHERE recipe_id=?', (rid,)).fetchone()[0] if self.repo.connection.execute('SELECT revision FROM refinement_heads WHERE recipe_id=?', (rid,)).fetchone() else None, 'graph': None}
        if layer in {"raw", "refined"}:
            current_recipe = next((x for x in self._recipe_rows() if x["asset_id"] == aid), None)
            if not current_recipe: raise KBError(404, "记录不存在", "not_found")
            try:
                recipe_env = self.repo.get("recipe", aid, revision)
            except KeyError:
                raise KBError(404, "记录版本不存在", "not_found")
            recipe = {**current_recipe, "payload": recipe_env.payload, "env": recipe_env, "revision": revision}
            payload = recipe_env.payload.get(layer)
            if layer == "refined" and payload is None:
                row = self.repo.connection.execute("SELECT refined_json FROM refined_recipes WHERE recipe_id=? AND revision=?", (recipe["recipe_id"], revision)).fetchone()
                payload = json.loads(row[0]) if row else None
            if payload is None: raise KBError(404, "该层数据不存在", "not_found")
            env = recipe["env"]
        else:
            kind = "process" if layer == "process" else "artifact"
            try: env = self.repo.get(kind, aid, revision)
            except KeyError: raise KBError(404, "记录不存在", "not_found")
            payload = env.payload
        history = []
        history_kind = "recipe" if layer in {"raw", "refined"} else ("process" if layer == "process" else "artifact")
        for ref in self.repo.revisions(history_kind, aid):
            meta = self.repo.get(history_kind, aid, ref.revision).revision
            history.append({"revision": ref.revision, "status": meta.status, "created_at": meta.created_at.isoformat(), "key": self.key(layer, aid, ref.revision)})
        graph = self._graph_payload(layer, payload)
        if graph and layer == "device":
            device_id = env.natural_keys.get("device_id") or payload.get("device_id", "")
            graph.update(device_id=device_id, display_name=display_name(device_id))
        is_archived = self._archived(layer, aid, revision) or (layer in {"raw", "refined"} and recipe.get("deleted", False))
        return {"summary": self._summary(layer, env=env, recipe=recipe) if layer in {"raw", "refined"} else self._summary(layer, env=env),
                "payload": payload, "sources": [x.__dict__ for x in env.provenance.inputs], "history": history,
                "editable_fields": (['name', 'ingredients', 'steps'] if layer == 'refined' else ['description'] if layer == 'process' else []),
                "warnings": [], "archived": is_archived, "graph": graph}

    @staticmethod
    def _graph_payload(layer: str, payload: dict[str, Any]) -> dict[str, Any] | None:
        if layer == "process":
            nodes, edges = [], []
            def visit(node: dict[str, Any], parent: str | None = None):
                fid = node.get("function_id")
                if not fid: return
                nodes.append({"id": fid, "label": node.get("name", fid), "level": node.get("level", ""),
                              "kind": node.get("kind", ""), "params": node.get("params", {}), "raw": node})
                if parent: edges.append({"source": parent, "target": fid, "kind": "contains"})
                for dependency in node.get("params", {}).get("depends_on", []) or node.get("constraints", {}).get("depends_on", []) or []:
                    edges.append({"source": dependency, "target": fid, "kind": "depends_on"})
                for child in node.get("children", []) or []: visit(child, fid)
            visit(payload.get("root_function", {}))
            return {"type": "standard", "nodes": nodes, "edges": edges}
        if layer == "device":
            execution = payload.get("payload", {}).get("execution", {})
            calls = execution.get("calls", []) if isinstance(execution, dict) else []
            if calls:
                nodes = [{"id": f"call-{i}", "label": value, "index": i, "editable": isinstance(value, str) and value.startswith("device."), "raw": value}
                         for i, value in enumerate(calls)]
                return {"type": "device", "nodes": nodes, "edges": [{"source": nodes[i - 1]["id"], "target": nodes[i]["id"], "kind": "sequence"} for i in range(1, len(nodes))]}
            workflow = payload.get("payload", {}).get("cooking_workflow", [])
            nodes = [{"id": step.get("step_id", str(i)), "label": step.get("instruction", step.get("action", str(i))), "index": i, "editable": True, "raw": step}
                     for i, step in enumerate(workflow)]
            return {"type": "device", "nodes": nodes, "edges": [{"source": nodes[i - 1]["id"], "target": nodes[i]["id"], "kind": "sequence"} for i in range(1, len(nodes))]}
        return None

    def _event(self, layer, aid, rev, action, reason="", before=None, after=None, detail=None):
        self.repo.connection.execute("INSERT INTO kb_events(layer,asset_id,revision,action,reason,before_revision,after_revision,detail_json,created_at) VALUES(?,?,?,?,?,?,?,?,?)",
                                     (layer, aid, rev, action, reason, before, after, json.dumps(detail or {}, ensure_ascii=False), _now()))

    @mutation
    def edit(self, key: str, base_revision: int, selector: dict[str, Any], changes: dict[str, Any], reason: str = "") -> dict[str, Any]:
        layer, aid, revision = self.decode_key(key)
        if layer not in {"process", "device"}:
            raise KBError(422, "该层通过专用菜谱接口维护", "unsupported_edit")
        if revision != base_revision: raise KBError(409, "基线版本已变化", "revision_conflict")
        kind = "process" if layer == "process" else "artifact"
        try: current = self.repo.get(kind, aid)
        except KeyError: raise KBError(404, "记录不存在", "not_found")
        if current.revision.revision != base_revision or self._archived(layer, aid, base_revision):
            raise KBError(409, "记录已变化或已归档", "revision_conflict")
        payload = json.loads(json.dumps(current.payload, ensure_ascii=False))
        if layer == "process":
            fid = selector.get("function_id")
            if not fid: raise KBError(422, "标准工艺编辑需要 function_id", "invalid_selector")
            node = self._find_function(payload.get("root_function", {}), fid)
            if node is None: raise KBError(404, "未找到工艺函数", "node_not_found")
            allowed = {"description"}
            if set(changes) - allowed: raise KBError(422, "只允许修改 description", "invalid_field")
            node.setdefault("params", {}).update(changes)
            validate_standard_process(payload)
        else:
            try:
                edit_device(payload, selector, changes)
            except (ValueError, KeyError, TypeError, IndexError) as exc:
                raise KBError(422, str(exc), "invalid_device_parameters") from exc
        new_key = f"kb-manual:{uuid4().hex}"
        ref = self.repo.put(kind, payload, natural_keys=current.natural_keys,
                            provenance=Provenance("kb-manual", "1", inputs=current.provenance.inputs + (ProvenanceInput(kind, aid, base_revision, current.revision.content_hash, current.revision.semantic_fingerprint),), metadata={"reason": reason, "base_revision": base_revision}), gen_key=new_key, expected_revision=base_revision)
        self._event(layer, aid, ref.revision, "edited", reason, base_revision, ref.revision, {"selector": selector, "changes": changes})
        self.repo._commit()
        return {"status": "saved", "revision": ref.revision, "key": self.key(layer, aid, ref.revision), "changed": changes,
                "affected": [] if layer == "device" else ["device artifacts", "graph projections"]}

    @staticmethod
    def _find_function(node: dict[str, Any], fid: str):
        if node.get("function_id") == fid: return node
        for child in node.get("children") or []:
            found = KnowledgeBaseService._find_function(child, fid)
            if found: return found
        return None

    @mutation
    def archive(self, key: str, base_revision: int, reason: str = "") -> dict[str, Any]:
        layer, aid, revision = self.decode_key(key)
        if layer == "raw": raise KBError(422, "原始菜谱使用整菜删除接口", "unsupported_archive")
        if revision != base_revision: raise KBError(409, "基线版本已变化", "revision_conflict")
        kind = "recipe" if layer == "refined" else ("process" if layer == "process" else "artifact")
        try:
            current = self.repo.get(kind, aid)
            if current.revision.revision != base_revision:
                raise KBError(409, "current revision changed", "revision_conflict")
            self.repo.get(kind, aid, revision)
        except KeyError: raise KBError(404, "记录不存在", "not_found")
        if self.repo.connection.execute("SELECT 1 FROM execution_tasks WHERE ((process_asset_id=? AND process_revision=?) OR (artifact_asset_id=? AND artifact_revision=?)) AND status NOT IN ('cancelled')", (aid, revision, aid, revision)).fetchone() and layer in {"process", "device"}:
            raise KBError(409, "活动任务引用该版本，不能归档", "active_reference")
        self.repo.connection.execute("INSERT OR IGNORE INTO kb_archive(layer,asset_id,revision,deleted_at,reason) VALUES(?,?,?,?,?)", (layer, aid, revision, _now(), reason))
        self._event(layer, aid, revision, "archived", reason)
        self.repo._commit()
        return {"status": "archived", "key": key, "layer": layer, "revision": revision}

    @mutation
    def restore(self, key: str) -> dict[str, Any]:
        layer, aid, revision = self.decode_key(key)
        row = self.repo.connection.execute("SELECT 1 FROM kb_archive WHERE layer=? AND asset_id=? AND revision=?", (layer, aid, revision)).fetchone()
        if not row: raise KBError(404, "归档记录不存在", "not_found")
        self.repo.connection.execute("DELETE FROM kb_archive WHERE layer=? AND asset_id=? AND revision=?", (layer, aid, revision))
        self._event(layer, aid, revision, "restored")
        self.repo._commit()
        return {"status": "restored", "key": key, "layer": layer, "revision": revision}

    def graphs(self, recipe_id: str) -> dict[str, Any]:
        recipe = next((x for x in self._recipe_rows() if x["recipe_id"] == recipe_id), None)
        if not recipe: raise KBError(404, "菜谱不存在", "not_found")
        process = self.repo.latest_for_recipe(recipe_id)["process"]
        old = bool(recipe["payload"].get("graph_json"))
        projections = []
        if process:
            projections = [x.__dict__ for x in self.repo.projections(process_ref=AssetRef('process', process.asset_id, process.revision.revision, process.revision.content_hash, process.revision.semantic_fingerprint))]
        return {"recipe_id": recipe_id, "legacy": {"available": old, "revision": recipe["revision"] if old else None},
                "v2": {"available": bool(projections), "projections": projections, "status": "missing" if not projections else "available"},
                "neo4j": {"configured": False, "instance_status": "unverified"}, "read_only": True}
