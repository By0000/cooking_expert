from __future__ import annotations

from dataclasses import asdict
from contextlib import contextmanager
from datetime import datetime, timezone
import json
import os
from functools import wraps
from pathlib import Path
import sqlite3
from typing import Any

from uuid import uuid4


def new_id() -> str:
    return str(uuid4())
from .models import AssetEnvelope, AssetRef, GraphProjectionRef, Provenance, ProvenanceInput, RevisionMeta
from .canonical import content_hash, semantic_fingerprint


class RevisionConflict(ValueError):
    """The caller's source revision is no longer current."""


def transactional(method):
    @wraps(method)
    def wrapped(self, *args, **kwargs):
        with self.atomic():
            return method(self, *args, **kwargs)
    return wrapped


class SQLiteAssetRepository:
    """SQLite registry plus content-addressed JSON files for the V2-4A main store."""

    def __init__(self, database: str | Path, blob_root: str | Path | None = None) -> None:
        self.database = Path(database)
        self.database.parent.mkdir(parents=True, exist_ok=True)
        self.blob_root = Path(blob_root) if blob_root is not None else self.database.parent / "assets"
        self.blob_root.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(self.database, timeout=15)
        self.connection.row_factory = sqlite3.Row
        self.connection.execute("PRAGMA foreign_keys = ON")
        ddl = Path(__file__).with_name("schema.sql").read_text(encoding="utf-8")
        self.connection.executescript(ddl)
        self._ensure_graph_edge_kind()
        from .refinement import initialize
        initialize(self.connection)
        self._atomic_depth = 0
        self._published = []

    def _ensure_graph_edge_kind(self):
        sql = self.connection.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='edges'").fetchone()[0]
        if "'recipe_to_graph'" in sql:
            return
        # SQLite cannot ALTER a CHECK constraint. Preserve row IDs and all row data.
        objects = self.connection.execute("SELECT sql FROM sqlite_master WHERE tbl_name='edges' AND type IN ('index','trigger') AND sql IS NOT NULL").fetchall()
        tables = self.connection.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        if any(fk[2] == 'edges' for table in tables for fk in self.connection.execute(
                'PRAGMA foreign_key_list("' + table[0].replace('"', '""') + '")')):
            raise ValueError('edges has external foreign keys; explicit migration is required')
        create = sql.replace('CREATE TABLE edges', 'CREATE TABLE edges_graph_files', 1).replace(
            "'video_to_recipe'", "'video_to_recipe', 'recipe_to_graph'")
        if create == sql or 'edges_graph_files' not in create:
            raise ValueError('unsupported edges DDL')
        self.connection.execute('BEGIN IMMEDIATE')
        try:
            self.connection.execute(create)
            self.connection.execute('INSERT INTO edges_graph_files(rowid,src_asset_id,src_revision,dst_asset_id,dst_revision,edge_kind,created_at) SELECT rowid,* FROM edges')
            self.connection.execute('DROP TABLE edges')
            self.connection.execute('ALTER TABLE edges_graph_files RENAME TO edges')
            for obj in objects:
                self.connection.execute(obj[0])
            self.connection.commit()
        except BaseException:
            self.connection.rollback()
            raise

    @contextmanager
    def atomic(self):
        """Keep application state and existing asset writes in one recovery unit."""
        outer = self._atomic_depth == 0
        if outer:
            self.connection.execute("BEGIN IMMEDIATE")
            self._published = []
        self._atomic_depth += 1
        try:
            yield
            if outer:
                self.connection.commit()
        except BaseException:
            if outer:
                self.connection.rollback()
                for path in reversed(self._published):
                    path.unlink(missing_ok=True)
            raise
        finally:
            self._atomic_depth -= 1
            if outer:
                self._published = []

    def _publish(self, target, payload):
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = target.with_name(target.name + "." + uuid4().hex + ".tmp")
        try:
            with temporary.open("x", encoding="utf-8") as stream:
                stream.write(json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
                stream.flush()
                os.fsync(stream.fileno())
            if target.exists():
                if json.loads(target.read_text(encoding="utf-8")) != payload:
                    raise ValueError("immutable blob collision")
            else:
                temporary.replace(target)
                self._published.append(target)
        finally:
            temporary.unlink(missing_ok=True)

    def _commit(self):
        if not self._atomic_depth:
            self.connection.commit()

    def identity_code(self, recipe_id: str) -> str | None:
        row = self.connection.execute('SELECT code FROM recipe_identity_tags WHERE recipe_id=?', (recipe_id,)).fetchone()
        if row is None:
            return None
        code = row[0]
        if not isinstance(code, str) or len(code) != 3 or not code.isascii() or not code.isdigit() or not 54 <= int(code) <= 999:
            raise ValueError(f'标识编号不合法 {recipe_id} / btbu_robot')
        return code

    def validate_identity_recipe(self, recipe_id: str) -> None:
        row = self.connection.execute('''SELECT a.natural_keys,r.status FROM assets a JOIN revisions r USING(asset_id)
            WHERE a.asset_id=? AND a.asset_kind='recipe' ORDER BY r.revision DESC LIMIT 1''', (f'recipe:{recipe_id}',)).fetchone()
        if row is None:
            raise ValueError(f'主菜谱不存在 {recipe_id} / btbu_robot')
        keys = json.loads(row['natural_keys'])
        if keys.get('source_variant') or keys.get('recipe_id') != recipe_id:
            raise ValueError(f'仅支持主菜谱 {recipe_id} / btbu_robot')
        if row['status'] != 'valid':
            raise ValueError(f'菜谱不是有效版本 {recipe_id} / btbu_robot')
        deleted = self.connection.execute('SELECT deleted_at FROM recipe_metadata WHERE recipe_id=?', (recipe_id,)).fetchone()
        if deleted and deleted[0] is not None:
            raise ValueError(f'菜谱已删除 {recipe_id} / btbu_robot')

    def ensure_identity_code(self, recipe_id: str) -> str:
        from cooking.scope import RECIPE_IDS
        with self.atomic():
            # Re-check eligibility even for allocated IDs; retirement never releases their codes.
            self.validate_identity_recipe(recipe_id)
            if recipe_id in RECIPE_IDS:
                raise ValueError(f'静态目录菜谱不分配动态编号 {recipe_id} / btbu_robot')
            code = self.identity_code(recipe_id)
            if code is not None:
                return code
            maximum = self.connection.execute('SELECT max(CAST(code AS INTEGER)) FROM recipe_identity_tags').fetchone()[0]
            number = 54 if maximum is None else maximum + 1
            if number > 999:
                raise ValueError(f'标识编号已用尽 {recipe_id} / btbu_robot')
            code = f'{number:03d}'
            self.connection.execute('INSERT INTO recipe_identity_tags(recipe_id,code,created_at) VALUES(?,?,?)',
                                    (recipe_id, code, _now()))
            return code

    def close(self) -> None:
        self.connection.close()

    def __enter__(self) -> "SQLiteAssetRepository":
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    @transactional
    def put(self, kind: str, payload: dict[str, Any], *, natural_keys: dict[str, str], provenance: Provenance, gen_key: str, status: str = "valid", hit_eligible: bool = True, expected_revision: int | None = None) -> AssetRef:
        now = _now()
        payload_hash = content_hash(payload)
        semantic = _semantic_for(kind, payload)
        asset_id = _asset_id(kind, natural_keys)
        encoded_keys = json.dumps(natural_keys, ensure_ascii=False, sort_keys=True)
        row = self.connection.execute("SELECT asset_id FROM assets WHERE asset_id = ?", (asset_id,)).fetchone()
        if row is None:
            self.connection.execute("INSERT INTO assets(asset_id, asset_kind, natural_keys, created_at) VALUES (?, ?, ?, ?)", (asset_id, kind, encoded_keys, now))
        existing = self.connection.execute(
            "SELECT revision, content_hash, semantic_fingerprint, gen_key, schema_name, schema_version, status, created_at, blob_path, bytes FROM revisions WHERE asset_id = ? ORDER BY revision DESC LIMIT 1",
            (asset_id,),
        ).fetchone()
        actual_revision = existing["revision"] if existing else 0
        if expected_revision is not None and actual_revision != expected_revision:
            raise RevisionConflict(f"expected revision {expected_revision}, current {actual_revision}")
        if existing is not None and existing["content_hash"] == payload_hash and existing["gen_key"] == gen_key:
            return AssetRef(kind, asset_id, existing["revision"], payload_hash, existing["semantic_fingerprint"])
        revision = (existing["revision"] + 1) if existing is not None else 1
        relative = Path(kind) / asset_id.replace(":", "_") / f"r{revision}.json"
        target = self.blob_root / relative
        self._publish(target, payload)
        self.connection.execute(
            " ".join((
                "INSERT INTO revisions(asset_id, revision, content_hash, semantic_fingerprint, gen_key,",
                "schema_name, schema_version, provenance, status, blob_path, bytes, created_at)",
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            )),
            (asset_id, revision, payload_hash, semantic, gen_key, kind, _schema_version(kind, payload), json.dumps(asdict(provenance), ensure_ascii=False), status, str(relative), target.stat().st_size, now),
        )
        self.connection.execute("UPDATE revisions SET hit_eligible=? WHERE asset_id=? AND revision=?", (int(hit_eligible), asset_id, revision))
        self.connection.execute("INSERT OR REPLACE INTO generations(gen_key, asset_id, revision) VALUES (?, ?, ?)", (gen_key, asset_id, revision))
        if kind == 'recipe':
            from .refinement import recipe_saved
            recipe_saved(self, self.get(kind, asset_id, revision), new=existing is None)
        self._commit()
        return AssetRef(kind, asset_id, revision, payload_hash, semantic)

    def get(self, kind: str, asset_id: str, revision: int | None = None) -> AssetEnvelope:
        query = "SELECT a.asset_kind, a.natural_keys, r.* FROM assets a JOIN revisions r ON r.asset_id = a.asset_id WHERE a.asset_id = ? AND a.asset_kind = ?"
        params: list[Any] = [asset_id, kind]
        if revision is None:
            query += " ORDER BY r.revision DESC LIMIT 1"
        else:
            query += " AND r.revision = ?"
            params.append(revision)
        row = self.connection.execute(query, params).fetchone()
        if row is None:
            raise KeyError(f"asset revision not found: {kind}:{asset_id}:{revision or 'latest'}")
        payload = json.loads((self.blob_root / row["blob_path"]).read_text(encoding="utf-8"))
        return AssetEnvelope(kind, asset_id, RevisionMeta(row["revision"], row["content_hash"], row["semantic_fingerprint"], row["gen_key"], row["schema_name"], row["schema_version"], row["status"], datetime.fromisoformat(row["created_at"])), payload, json.loads(row["natural_keys"]), _provenance(json.loads(row["provenance"])))

    def find_by_natural_key(self, kind: str, key: str, value: str) -> list[AssetRef]:
        query = " ".join((
            "SELECT a.asset_id, r.* FROM assets a JOIN revisions r ON r.asset_id = a.asset_id",
            "WHERE a.asset_kind = ? AND json_extract(a.natural_keys, '$.' || ?) = ?",
            "AND r.revision = (SELECT MAX(r2.revision) FROM revisions r2 WHERE r2.asset_id = a.asset_id)",
        ))
        rows = self.connection.execute(query, (kind, key, value)).fetchall()
        return [_ref(kind, row) for row in rows]

    def find_by_content_hash(self, kind: str, value: str) -> list[AssetRef]:
        rows = self.connection.execute("SELECT a.asset_id, r.* FROM assets a JOIN revisions r ON r.asset_id = a.asset_id WHERE a.asset_kind = ? AND r.content_hash = ?", (kind, value)).fetchall()
        return [_ref(kind, row) for row in rows]

    def find_by_semantic(self, kind: str, value: str) -> list[AssetRef]:
        rows = self.connection.execute("SELECT a.asset_id, r.* FROM assets a JOIN revisions r ON r.asset_id = a.asset_id WHERE a.asset_kind = ? AND r.semantic_fingerprint = ? AND r.status = 'valid'", (kind, value)).fetchall()
        return [_ref(kind, row) for row in rows]

    def find_by_gen_key(self, gen_key: str) -> AssetRef | None:
        query = " ".join((
            "SELECT a.asset_kind, r.* FROM generations g JOIN assets a ON a.asset_id = g.asset_id",
            "JOIN revisions r ON r.asset_id = g.asset_id AND r.revision = g.revision",
            "WHERE g.gen_key = ? AND r.status = 'valid' AND r.hit_eligible = 1",
        ))
        row = self.connection.execute(query, (gen_key,)).fetchone()
        return None if row is None else _ref(row["asset_kind"], row)

    def revisions(self, kind: str, asset_id: str) -> list[AssetRef]:
        return [_ref(kind, row) for row in self.connection.execute("SELECT * FROM revisions WHERE asset_id = ? ORDER BY revision", (asset_id,)).fetchall()]

    def mark_superseded(self, ref: AssetRef, by: AssetRef) -> None:
        if by.asset_id != ref.asset_id or by.revision <= ref.revision:
            raise ValueError("expected a newer revision of the same asset")
        if not self.connection.execute(
            "SELECT 1 FROM revisions WHERE asset_id=? AND revision=? AND status='valid'",
            (by.asset_id, by.revision)
        ).fetchone():
            raise ValueError("replacement must be a valid persisted revision")
        self.connection.execute(
            "UPDATE revisions SET status='legacy', hit_eligible=0 WHERE asset_id=? AND revision=? AND status='valid'",
            (ref.asset_id, ref.revision))
        self._commit()

    def add_edge(self, src: AssetRef, dst: AssetRef, edge_kind: str) -> None:
        self.connection.execute("INSERT OR IGNORE INTO edges VALUES (?, ?, ?, ?, ?, ?)", (src.asset_id, src.revision, dst.asset_id, dst.revision, edge_kind, _now()))
        self._commit()

    def record_attempt(self, gen_key: str, stage: str, ok: bool, error: str | None = None) -> None:
        self.connection.execute("INSERT INTO generation_attempts VALUES (?, ?, ?, ?, ?)", (gen_key, stage, int(ok), error, _now()))
        self._commit()

    @transactional
    def put_projection(self, process_ref: AssetRef, graph_doc: dict[str, Any], *, gen_key: str, generator: dict[str, str]) -> GraphProjectionRef:
        graph_hash = content_hash(graph_doc)
        # Hash the directory identity too: external Recipe IDs must not become filesystem paths.
        relative = Path("graph") / content_hash(process_ref.asset_id).split(":", 1)[1] / f"{graph_hash.split(':', 1)[1]}.json"
        target = self.blob_root / relative
        self._publish(target, graph_doc)
        query = " ".join((
            "INSERT INTO graph_projections(process_asset_id, process_revision, graph_content_hash, graph_schema_version,",
            "gen_key, blob_path, bytes, projection_generator_id, projection_generator_version, created_at)",
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            "ON CONFLICT(process_asset_id, process_revision, graph_content_hash) DO UPDATE SET",
            "created_at=excluded.created_at, neo4j_import_status='pending', neo4j_imported_at=NULL",
        ))
        version = str(graph_doc.get("schema_version", "1"))
        if True:
            self.connection.execute(query, (process_ref.asset_id, process_ref.revision, graph_hash, version, gen_key,
                                           str(relative), target.stat().st_size, generator["id"], generator["version"], _now()))
        return GraphProjectionRef(process_ref.asset_id, process_ref.revision, graph_hash, version, gen_key,
                                  generator["id"], generator["version"])

    def get_projection(self, process_ref: AssetRef) -> dict[str, Any] | None:
        row = self.connection.execute("SELECT blob_path FROM graph_projections WHERE process_asset_id = ? AND process_revision = ? ORDER BY created_at DESC LIMIT 1", (process_ref.asset_id, process_ref.revision)).fetchone()
        return json.loads((self.blob_root / row["blob_path"]).read_text(encoding="utf-8")) if row else None

    def projections(self, process_ref: AssetRef) -> list[GraphProjectionRef]:
        query = "SELECT * FROM graph_projections WHERE process_asset_id=? AND process_revision=? ORDER BY created_at"
        rows = self.connection.execute(query, (process_ref.asset_id, process_ref.revision)).fetchall()
        return [GraphProjectionRef(r["process_asset_id"], r["process_revision"], r["graph_content_hash"],
                                   r["graph_schema_version"], r["gen_key"], r["projection_generator_id"],
                                   r["projection_generator_version"], r["neo4j_import_status"]) for r in rows]

    def latest_projection(self, process_ref: AssetRef) -> GraphProjectionRef | None:
        refs = self.projections(process_ref)
        return refs[-1] if refs else None

    def mark_neo4j(self, projection_ref: GraphProjectionRef, status: str) -> None:
        if status not in {"pending", "imported", "failed"}:
            raise ValueError("unknown graph synchronization status")
        query = " ".join((
            "UPDATE graph_projections SET neo4j_import_status=?, neo4j_imported_at=?",
            "WHERE process_asset_id=? AND process_revision=? AND graph_content_hash=?",
        ))
        with self.connection:
            cursor = self.connection.execute(query, (status, _now() if status == "imported" else None,
                                                     projection_ref.process_asset_id, projection_ref.process_revision,
                                                     projection_ref.graph_content_hash))
            if cursor.rowcount != 1:
                raise KeyError("graph projection does not exist")

    def latest_for_recipe(self, recipe_id: str) -> dict[str, AssetEnvelope | None]:
        recipe = self.find_by_natural_key("recipe", "recipe_id", recipe_id)
        process = self.find_by_natural_key("process", "recipe_id", recipe_id)
        def primary(kind, refs):
            envelopes = [self.get(kind, ref.asset_id) for ref in refs]
            envelopes = [e for e in envelopes if not e.natural_keys.get("source_variant")]
            return envelopes[0] if envelopes else None
        return {"recipe": primary("recipe", recipe), "process": primary("process", process)}

    @staticmethod
    def _semantic_for_payload(kind: str, payload: dict[str, Any]) -> str | None:
        return _semantic_for(kind, payload)


def _asset_id(kind: str, natural_keys: dict[str, str]) -> str:
    if natural_keys.get("source_variant"):
        # Conflict identities keep the original Recipe ID without replacing its primary asset.
        identity = {k: v for k, v in natural_keys.items()}
        return f"{kind}:legacy:{content_hash(identity).split(':', 1)[1]}"
    if kind == "artifact" and natural_keys.get("recipe_id") and natural_keys.get("device_id"):
        logical_id = f"{natural_keys['recipe_id']}:{natural_keys['device_id']}"
    elif kind == "artifact" and natural_keys.get("recipe_id") and natural_keys.get("category"):
        logical_id = f"{natural_keys['recipe_id']}:{natural_keys['category']}"
    else:
        logical_id = natural_keys.get("recipe_id") or natural_keys.get("device_id") or natural_keys.get("video_id")
    return f"{kind}:{logical_id}" if logical_id else f"{kind}:{new_id()}"


def _semantic_for(kind: str, payload: dict[str, Any]) -> str | None:
    if kind not in {"recipe", "process"}:
        return None
    if kind == "recipe" and "recipe_id" in payload:
        payload = {key: value for key, value in payload.items() if key not in {"recipe_id", "name"}}
        canonical = payload.get("canonical")
        if isinstance(canonical, dict):
            canonical = dict(canonical)
            canonical.pop("name", None)
            payload["canonical"] = canonical
        return "sha256:" + content_hash(payload).split(":", 1)[1]
    return semantic_fingerprint(payload, kind)


def _schema_version(kind: str, payload: dict[str, Any]) -> str:
    return str(payload.get("schema_version", "1.0"))


def _ref(kind: str, row: sqlite3.Row) -> AssetRef:
    return AssetRef(kind, row["asset_id"], row["revision"], row["content_hash"], row["semantic_fingerprint"])


def _provenance(value: dict[str, Any]) -> Provenance:
    return Provenance(value["generator_id"], value["generator_version"], tuple(ProvenanceInput(**item) for item in value.get("inputs", [])), value.get("config_digest"), value.get("metadata"))


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()

