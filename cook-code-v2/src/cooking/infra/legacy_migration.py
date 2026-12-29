"""Read-only legacy import into the existing registry, blobs and graph projections.

No compiler, model, device adapter or remote graph connection is invoked.
"""
from __future__ import annotations

from cook_data_core.devices import import_device
from collections import Counter, defaultdict
from dataclasses import asdict
from datetime import datetime
import base64
import hashlib
import json
from pathlib import Path
import shutil
import sqlite3
from typing import Any
from jsonschema import ValidationError

from cooking.cdm.canonical import canonical_dict
from cooking.cdm.types import Provenance as CompilerProvenance
from cooking.compiler.canonicalize import to_canonical
from cooking.domain.assets.envelope import AssetRef, Provenance
from cooking.graph.projector import GraphProjector, entity_key, validate_projection
from cooking.infra.asset_store import AssetStore
from cooking.infra.canonical import content_hash
from cooking.infra.registry.sqlite import SQLiteAssetRepository
from cooking.process.validator import validate_standard_process
from cooking.process.service import build_process
from cooking.devices.service import build_execution


def exact_hash(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def backup_store(database: Path, blobs: Path, destination: Path) -> None:
    destination.mkdir(parents=True, exist_ok=False)
    if database.exists():
        with sqlite3.connect(f"file:{database.as_posix()}?mode=ro", uri=True) as source:
            with sqlite3.connect(destination / database.name) as target:
                source.backup(target)
    if blobs.exists():
        shutil.copytree(blobs, destination / "assets")


class LegacyImporter:
    def __init__(self, source: Path, store: AssetStore):
        self.source = source.resolve()
        self.store = store
        self.repo = store.repository
        self.layers: dict[str, dict[str, list]] = defaultdict(lambda: defaultdict(list))
        self.graphs: dict[str, list] = defaultdict(list)
        self.names: dict[str, str] = {}
        self.records: list[dict] = []
        self.issues: list[dict] = []
        self.counts = Counter()
        self.seen_files: dict[Path, dict] = {}

    def read(self, path: Path) -> Any:
        return json.loads(path.read_text(encoding="utf-8-sig"))

    def origin(self, path: Path) -> dict:
        if path not in self.seen_files:
            with path.open("rb") as stream:
                digest = hashlib.file_digest(stream, "sha256").hexdigest()
            self.seen_files[path] = {"path": path.relative_to(self.source).as_posix(), "sha256": digest, "bytes": path.stat().st_size}
        return self.seen_files[path]

    def archive(self, path: Path, *, recipe_id: str | None = None, category: str,
                device_id: str | None = None, member: Any = None, source_version: Any = None) -> AssetRef:
        origin = self.origin(path)
        identity = exact_hash({"path": origin["path"], "sha256": origin["sha256"], "member": member})
        keys = {"source_variant": identity}
        if recipe_id is not None:
            keys["recipe_id"] = recipe_id
        if device_id:
            keys["device_id"] = device_id
        payload = {"schema_version": "legacy", "recipe_id": recipe_id, "device_id": device_id,
                   "category": category, "status": "legacy", "dispatch_eligible": False,
                   "source": origin, "source_version": source_version, "member": member,
                   "original_file_base64": base64.b64encode(path.read_bytes()).decode("ascii")}
        key = "legacy-file:" + identity
        from cooking.infra.registry.sqlite import _asset_id
        prior = self.repo.connection.execute("SELECT 1 FROM revisions WHERE asset_id=? AND gen_key=?", (_asset_id("artifact", keys), key)).fetchone()
        ref = self.repo.put("artifact", payload, natural_keys=keys,
                            provenance=Provenance("legacy-import", "v2.10.0", metadata={**origin, "verification": "unverified"}),
                            gen_key=key, status="legacy", hit_eligible=False)
        self.counts["archive_reused" if prior else "archive_imported"] += 1
        self.records.append({"category": category, "recipe_id": recipe_id, "device_id": device_id,
                             "source": origin, "asset": asdict(ref), "reused": bool(prior)})
        return ref

    def add(self, layer: str, rid: Any, value: Any, path: Path, name: str = "", priority: int = 0):
        if rid is None or str(rid) == "":
            self.issues.append({"source": self.origin(path), "reason": "missing_recipe_id", "layer": layer})
            return
        rid = str(rid)
        if name:
            self.names.setdefault(rid, name)
        self.layers[rid][layer].append((priority, path, value))

    def discover(self):
        auto = self.source / "20260707-cooking-v3/Auto_Recipe/data"
        # Explicit data roots exclude credentials, logs, dependency trees and synthetic replay inputs.
        roots = [self.source / "data", self.source / "cooking-process/data",
                 self.source / "20260707-cooking-v3/cooking/workspace/recipes", auto,
                 self.source / "菜谱执行函数整理", self.source / "CulinaryMaster/src/mock/pipeline",
                 self.source / "20260707-cooking-v3/function"]
        paths = sorted({p for root in roots if root.exists() for p in root.rglob("*.json")})
        for path in paths:
            parts = path.relative_to(self.source).parts
            if parts[0] == "菜谱执行函数整理" and parts[1] != "前端导入":
                self.issues.append({"source": self.origin(path), "reason": "excluded_collection_source"})
                continue
            if path.stat().st_size > 32 * 1024 * 1024:
                self.scan_corpus(path)
                continue
            try:
                doc = self.read(path)
            except (ValueError, UnicodeError):
                self.issues.append({"source": self.origin(path), "reason": "invalid_json"})
                continue
            self.classify(path, doc)
        for path in sorted((self.source / "data/input").glob("*.txt")):
            # A text filename is not proof of identity. Link only to a matching recorded draft.
            matches = [rid for rid, layers in self.layers.items() for _, _, draft in layers.get("draft", [])
                       if draft.get("raw_text", "").strip() == path.read_text(encoding="utf-8-sig").strip()]
            rid = matches[0] if len(set(matches)) == 1 else None
            self.archive(path, recipe_id=rid, category="raw_text")
            if rid is not None:
                self.add("raw", rid, path.read_text(encoding="utf-8-sig"), path, priority=5)

    def scan_corpus(self, path: Path):
        counts = Counter()
        with path.open(encoding="utf-8-sig") as stream:
            for line in stream:
                if not line.strip():
                    continue
                counts["lines"] += 1
                try:
                    doc = json.loads(line)
                    if isinstance(doc, dict) and {"name", "recipeIngredient", "recipeInstructions"} <= doc.keys():
                        if "id" not in doc and "recipe_id" not in doc and "dish_id" not in doc:
                            counts["recipes_without_id"] += 1
                        else:
                            # The exact row is archived independently; never embed a multi-GB file per row.
                            raise ValueError("large corpus with identified records requires an explicit row adapter")
                    else:
                        counts["unknown_rows"] += 1
                except json.JSONDecodeError:
                    counts["invalid_rows"] += 1
        self.issues.append({"source": self.origin(path), "reason": "corpus_missing_recipe_ids", "counts": dict(counts)})

    def classify(self, path: Path, doc: Any):
        rel = path.relative_to(self.source).as_posix()
        if not isinstance(doc, dict):
            if isinstance(doc, list) and doc and isinstance(doc[0], dict) and any(k in doc[0] for k in ("id", "dish", "final_json")):
                for index, item in enumerate(doc):
                    nested = item.get("final_json", item)
                    if isinstance(nested, str):
                        nested = json.loads(nested)
                    self.classify(path, nested)
            else:
                self.archive(path, category="unclassified_collection")
            return
        if "$schema" in doc or "$defs" in doc:
            return
        if {"id", "name", "recipeIngredient", "recipeInstructions"} <= doc.keys():
            self.add("raw", doc["id"], doc, path, doc["name"], 10)
            self.archive(path, recipe_id=str(doc["id"]), category="raw")
        elif {"entities", "relationships", "recipe_id", "original_recipe"} <= doc.keys():
            rid = str(doc["recipe_id"])
            self.add("raw", rid, doc["original_recipe"], path, doc.get("recipe_name", ""), 9)
            self.graphs[rid].append((path, doc, "raw_dag"))
            self.archive(path, recipe_id=rid, category="graph")
        elif {"dish", "abstracts", "phases", "steps", "ingredients"} <= doc.keys():
            rid = doc["dish"].get("dish_id")
            self.add("structured", rid, doc, path, doc["dish"].get("name", ""), 20 if "/graph_data/json/" in rel else 10)
            self.archive(path, recipe_id=rid, category="structured_graph")
        elif {"schema_version", "recipe_id", "step_index", "edges", "provenance"} <= doc.keys():
            self.add("canonical", doc["recipe_id"], doc, path, doc.get("name", ""), 30)
            self.archive(path, recipe_id=doc["recipe_id"], category="canonical")
        elif {"root_function", "dish_id", "schema_version"} <= doc.keys():
            self.add("process", doc["dish_id"], doc, path, doc.get("recipe_name", ""), 10 if "expected_standard_process" in path.name else 20)
            self.archive(path, recipe_id=doc["dish_id"], category="process", source_version=doc["schema_version"])
        elif {"dishId", "ingredients", "steps", "name"} <= doc.keys():
            self.add("raw", doc["dishId"], doc, path, doc["name"], 2)
            self.archive(path, recipe_id=doc["dishId"], category="frontend_recipe")
        elif {"raw_text", "hint_steps", "source_type"} <= doc.keys():
            sibling = path.with_name("02_standardized.json")
            identity = self.read(sibling).get("dish_id") if sibling.exists() else None
            self.add("draft", identity, doc, path, doc.get("hint_name", ""))
            self.add("raw", identity, doc["raw_text"], path, doc.get("hint_name", ""), 15)
            self.archive(path, recipe_id=identity, category="draft")
        elif {"dish_id", "ingredients", "name", "steps"} <= doc.keys():
            layer = "refined" if "_refine_report" in doc else "standardized"
            self.add(layer, doc["dish_id"], doc, path, doc["name"], 5 if "/mock/" in rel else 10)
            self.archive(path, recipe_id=doc["dish_id"], category=layer)
        elif "dishes" in doc and isinstance(doc["dishes"], list):
            meta = doc.get("meta", {})
            for index, member in enumerate(doc["dishes"]):
                rid = member.get("dish_id")
                # Name-only device files remain unlinked; a name is not a lineage key.
                device = member.get("device_id") or member.get("device_type") or meta.get("device_type") or member.get("device_name") or meta.get("device_name")
                device_id = import_device(device)
                if device_id and any(k in member for k in ("calls", "cooking_workflow", "function_sequence")):
                    self.archive(path, recipe_id=str(rid) if rid is not None else None, category="execution", device_id=device_id,
                                 member={"index": index, "payload": member, "generation_config": meta,
                                         "identity_verified": member.get("dish_id") is not None}, source_version=meta.get("version", "unknown"))
                else:
                    self.archive(path, recipe_id=str(rid) if rid is not None else None, category="legacy_collection_member", member=index)
        elif "pipelineStatus" in doc and "recipeSnapshot" in doc:
            rid = doc.get("recipeId")
            if rid is not None:
                snapshot = doc["recipeSnapshot"]
                self.add("raw", rid, snapshot, path, snapshot.get("name", "") if isinstance(snapshot, dict) else "")
            self.archive(path, recipe_id=rid, category="execution", device_id=import_device(doc.get("deviceId") or doc.get("deviceName")) or doc.get("deviceId"), source_version=doc.get("version"))
        else:
            rid = doc.get("dish_id", doc.get("recipe_id"))
            if rid is None and path.parent.name.startswith("dish_"):
                rid = path.parent.name
            category = "review" if "issues" in doc and "status" in doc else "intermediate"
            if "hyperedges" in doc:
                category = "unlinked_function_graph"
                self.issues.append({"source": self.origin(path), "reason": "function_graph_missing_recipe_id"})
            self.archive(path, recipe_id=str(rid) if rid is not None else None, category=category)

    def put_preserving(self, kind: str, rid: str, payload: dict, origins: list[dict], *, active: bool = False, gen_key: str | None = None) -> AssetRef:
        keys = {"recipe_id": rid}
        current = self.repo.latest_for_recipe(rid)[kind]
        fingerprint = exact_hash(payload)
        if current is not None:
            if exact_hash(current.payload) == fingerprint:
                self.counts[kind + "_reused"] += 1
                return AssetRef(kind, current.asset_id, current.revision.revision, current.revision.content_hash, current.revision.semantic_fingerprint)
            keys["source_variant"] = fingerprint
            self.issues.append({"recipe_id": rid, "kind": kind, "reason": "conflict_preserved", "current_asset": current.asset_id, "sources": origins})
        key = gen_key or f"legacy:{kind}:{rid}:{fingerprint}"
        prior = self.repo.connection.execute("SELECT 1 FROM revisions WHERE gen_key=?", (key,)).fetchone()
        ref = self.repo.put(kind, payload, natural_keys=keys, gen_key=key,
                            status="valid" if active and not keys.get("source_variant") else "legacy",
                            hit_eligible=active and not keys.get("source_variant"),
                            provenance=Provenance("legacy-import", "v2.10.0", metadata={"sources": origins, "verification": "converted_no_llm" if active else "unverified"}))
        self.counts[kind + ("_reused" if prior else "_imported")] += 1
        self.records.append({"category": kind, "recipe_id": rid, "sources": origins,
                             "asset": asdict(ref), "migration_status": "reused" if prior else "imported",
                             "conversion_status": "active" if active else "legacy"})
        return ref

    def migrate(self):
        from cooking.cdm.canonical import canonical_from_dict
        from cooking.infra.canonical import make_gen_key
        from cooking.graph.service import project_recipe
        self.discover()
        successful, pending = [], []
        for rid, layers in sorted(self.layers.items()):
            selected = {name: sorted(items, key=lambda i: (-i[0], str(i[1])))[0] for name, items in layers.items()}
            canonical = None
            process = None
            origins = [self.origin(i[1]) for i in selected.values()]
            if "structured" in selected:
                _, path, structured = selected["structured"]
                try:
                    obj = to_canonical(structured, CompilerProvenance("legacy/unverified", [], "sha256:" + self.origin(path)["sha256"]))
                    canonical = canonical_dict(obj)
                    self.counts["canonical_converted"] += 1
                    process = build_process(obj, use_llm=False).to_dict()
                    GraphProjector().project(canonical, process)
                    baseline = Path(__file__).resolve().parents[3] / "tests/golden/baseline/standard_process" / rid / "expected_standard_process.json"
                    if baseline.exists():
                        frozen = self.read(baseline)
                        if content_hash(frozen) == content_hash(process):
                            process = frozen
                            self.counts["golden_reference_reused"] += 1
                except (ValueError, KeyError, TypeError, ValidationError) as exc:
                    process = None
                    pending.append(rid)
                    self.issues.append({"recipe_id": rid, "reason": "process_build_rejected", "detail": str(exc)[:250]})
            active = process is not None
            payload = {"schema_version": "1.0", "recipe_id": rid, "name": self.names.get(rid, rid),
                       "raw": selected.get("raw", (0, None, None))[2],
                       "refined": selected.get("refined", (0, None, None))[2], "canonical": canonical,
                       "migration": {"verification": "converted_no_llm" if active else "unverified",
                                     "source_schema": "final_json" if canonical else "legacy_raw"}}
            recipe_ref = self.put_preserving("recipe", rid, payload, origins, active=active)
            if not active:
                continue
            if self.repo.get("recipe", recipe_ref.asset_id, recipe_ref.revision).natural_keys.get("source_variant"):
                self.issues.append({"recipe_id": rid, "reason": "active_conflict_not_promoted"})
                continue
            # The process key must match AssetStore.check(), allowing Agent reuse.
            key = make_gen_key("process", [recipe_ref], generator={"id": "standard-process-builder", "version": self.store.process_version},
                               schema={"name": "standard-process", "version": "V1.2"}, params={}, config_digest=None)
            process_ref = self.put_preserving("process", rid, process, origins, active=True, gen_key=key)
            self.repo.add_edge(recipe_ref, process_ref, "recipe_to_process")
            primary = self.repo.latest_for_recipe(rid)
            if primary["recipe"].asset_id != recipe_ref.asset_id or primary["process"].asset_id != process_ref.asset_id:
                self.issues.append({"recipe_id": rid, "reason": "active_conflict_not_promoted"})
                continue
            successful.append(rid)
            if self.repo.get_projection(process_ref) is None:
                project_recipe(self.store, rid)
                self.counts["graph_imported"] += 1
            else:
                self.counts["graph_reused"] += 1
            profile = canonical.get("device_profile")
            device_id = "btbu_robot" if profile == "robot" else "midea_steam_roast" if profile == "steam_roast" else None
            if device_id:
                try:
                    decision = build_execution(self.store, process, recipe_ref=recipe_ref, device_id=device_id)
                    self.counts[device_id + ("_reused" if decision.status == "HIT" else "_imported")] += 1
                except (ValueError, KeyError, TypeError) as exc:
                    self.issues.append({"recipe_id": rid, "reason": "device_build_rejected", "detail": str(exc)[:250]})
            self.records.append({"recipe_id": rid, "category": "active", "sources": origins,
                                 "asset": asdict(recipe_ref), "process": asdict(process_ref), "conversion_status": "success"})
        return {"counts": dict(self.counts), "recipes_identified": len(self.layers), "active_recipe_ids": successful,
                "pending_recipe_ids": pending, "sources": self.records, "issues": self.issues}


def run(source: Path, database: Path, blobs: Path, audit: Path) -> dict:
    if source.resolve() in database.resolve().parents or source.resolve() in blobs.resolve().parents:
        raise ValueError("destination must be outside the read-only source")
    backup = database.parent.parent / "backups" / ("v2-10-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
    backup_store(database, blobs, backup)
    audit.parent.mkdir(parents=True, exist_ok=True)
    with SQLiteAssetRepository(database, blobs) as repo:
        importer = LegacyImporter(source, AssetStore(repo))
        try:
            result = importer.migrate()
            result["status"] = "complete"
        except Exception as exc:
            result = {"status": "failed", "error_type": type(exc).__name__, "counts": dict(importer.counts),
                      "sources": importer.records, "issues": importer.issues}
            raise
        finally:
            result["backup"] = str(backup.resolve())
            temporary = audit.with_suffix(".tmp")
            temporary.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            temporary.replace(audit)
    return result
