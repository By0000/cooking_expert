from __future__ import annotations

from dataclasses import dataclass
from dataclasses import asdict
import json
from typing import Any

from cooking.cdm.canonical import canonical_dict, canonical_from_dict
from cooking.compiler.pipeline import CompileResult
from cooking.domain.assets.envelope import AssetRef, Provenance
from cooking.infra.canonical import make_gen_key
from cooking.process.service import build_process, process_llm_fill_enabled
from cooking.process.validator import validate_standard_process
from cooking.graph.legacy_json import to_legacy_graph_json
from cooking.graph.store import save_graph_file, ensure_graph_file
from cooking.scope import RECIPE_IDS

from .registry.sqlite import SQLiteAssetRepository


class DuplicateRecipeConflict(ValueError):
    def __init__(self, recipe_id: str, revision: int):
        self.recipe_id, self.existing_revision = recipe_id, revision
        super().__init__("已存在同名但内容不同的菜谱，未覆盖")


def _business_content(value):
    # Request equality ignores audit timestamps; persisted fingerprints remain unchanged.
    if isinstance(value, dict):
        return {k: _business_content(v) for k, v in value.items()
                if k not in {"provenance", "_source_provenance", "diagnostics", "source_ref", "_source_ref", "graph_json"}}
    if isinstance(value, list):
        return [_business_content(v) for v in value]
    return value


def _request_content(payload):
    value = json.dumps(_business_content(payload), ensure_ascii=False, sort_keys=True)
    return value.replace(payload["recipe_id"], "<recipe>")


@dataclass(frozen=True)
class AssetDecision:
    status: str
    recipe_id: str
    recipe: AssetRef | None = None
    process: AssetRef | None = None
    reason: str = ""


class AssetStore:
    """Application-facing persistence and hot-start coordinator for V2-4A."""

    def __init__(self, repository: SQLiteAssetRepository, *, compiler_version: str = "v2.4", process_version: str = "v2.4.0") -> None:
        self.repository = repository
        self.compiler_version = compiler_version
        self.process_version = process_version

    def save_compile_result(self, result: CompileResult, *, raw_content: Any = None, refined: dict[str, Any] | None = None, conflict: str = "append") -> AssetDecision:
        with self.repository.atomic():
            # A savepoint also makes failure safe inside review's outer transaction.
            targets = []
            if result.canonical is not None:
                rid = result.canonical.recipe_id
                for kind, aid in [('recipe', f'recipe:{rid}'), ('process', f'process:{rid}'),
                                  ('artifact', f'artifact:{rid}:structured_graph')]:
                    refs = self.repository.revisions(kind, aid)
                    rev = max((r.revision for r in refs), default=0) + 1
                    path = self.repository.blob_root / kind / aid.replace(':', '_') / f'r{rev}.json'
                    targets.extend(p for p in (path, path.with_suffix('.tmp')) if not p.exists())
            db = self.repository.connection
            db.execute('SAVEPOINT compile_assets')
            try:
                decision = self._save_compile_result(result, raw_content=raw_content, refined=refined, conflict=conflict)
                db.execute('RELEASE SAVEPOINT compile_assets')
                return decision
            except BaseException:
                db.execute('ROLLBACK TO SAVEPOINT compile_assets')
                db.execute('RELEASE SAVEPOINT compile_assets')
                for path in targets:
                    if path.exists():
                        path.unlink()
                raise

    def _save_compile_result(self, result: CompileResult, *, raw_content: Any, refined: dict[str, Any] | None, conflict: str) -> AssetDecision:
        if result.status != "ok" or result.canonical is None:
            raise ValueError("only successful Compiler results can be persisted")
        canonical = canonical_dict(result.canonical)
        recipe_id = result.canonical.recipe_id
        if conflict not in {"append", "reject"}:
            raise ValueError("unsupported conflict policy")
        recipe_payload = {"schema_version": "1.0", "recipe_id": recipe_id, "name": result.canonical.name, "raw": raw_content, "refined": refined if refined is not None else result.refined, "canonical": canonical}
        recipe_payload["graph_json"] = to_legacy_graph_json(result.canonical)
        provenance = Provenance(self.compiler_version, self.compiler_version, metadata={"source_hash": result.canonical.provenance.source_hash})
        existing = self.repository.latest_for_recipe(recipe_id)
        prior_recipe = existing["recipe"]
        prior_process = existing["process"]
        if conflict == "reject":
            for candidate in self.list_recipes(include_legacy=False):
                if candidate["name"].strip().casefold() == result.canonical.name.strip().casefold() and candidate["recipe_id"] != recipe_id:
                    other = self.repository.latest_for_recipe(candidate["recipe_id"])["recipe"]
                    other_process = self.repository.latest_for_recipe(candidate["recipe_id"])["process"]
                    if _request_content(other.payload) == _request_content(recipe_payload) and self.check(candidate["recipe_id"]).status == "HIT":
                        ensure_graph_file(self.repository, other)
                        return AssetDecision("HIT", candidate["recipe_id"],
                                             AssetRef("recipe", other.asset_id, other.revision.revision, other.revision.content_hash, other.revision.semantic_fingerprint),
                                             AssetRef("process", other_process.asset_id, other_process.revision.revision, other_process.revision.content_hash, other_process.revision.semantic_fingerprint),
                                             "matching named recipe reused")
                    raise DuplicateRecipeConflict(candidate["recipe_id"], other.revision.revision)
            legacy_activation = (prior_recipe is not None and prior_recipe.revision.status == 'legacy'
                                 and recipe_id in RECIPE_IDS)
            if prior_recipe and not legacy_activation and (prior_recipe.revision.status == 'legacy'
                    or _business_content(prior_recipe.payload) != _business_content(recipe_payload)):
                raise DuplicateRecipeConflict(recipe_id, prior_recipe.revision.revision)
        if prior_recipe is not None and prior_process is not None:
            prior_semantic = prior_recipe.revision.semantic_fingerprint
            candidate_semantic = self.repository._semantic_for_payload("recipe", recipe_payload)
            if prior_recipe.revision.status == "valid" and (prior_semantic == candidate_semantic or _business_content(prior_recipe.payload) == _business_content(recipe_payload)) and self.check(recipe_id).status == "HIT":
                ensure_graph_file(self.repository, prior_recipe)
                self.repository.record_attempt(prior_process.revision.gen_key, "process", True, "semantic HIT")
                return AssetDecision("HIT", recipe_id, AssetRef("recipe", prior_recipe.asset_id, prior_recipe.revision.revision, prior_recipe.revision.content_hash, prior_semantic), AssetRef("process", prior_process.asset_id, prior_process.revision.revision, prior_process.revision.content_hash, prior_process.revision.semantic_fingerprint), "recipe semantics unchanged")
        recipe_ref = self.repository.put("recipe", recipe_payload, natural_keys={"recipe_id": recipe_id}, provenance=provenance, gen_key=f"recipe:{recipe_id}")
        if recipe_id not in RECIPE_IDS:
            self.repository.ensure_identity_code(recipe_id)
        save_graph_file(self.repository, recipe_ref, recipe_payload['graph_json'])
        if result.standard_process is not None and result.process_metadata is not None:
            validate_standard_process(result.standard_process, result.canonical)
            process_payload, process_metadata = result.standard_process, result.process_metadata
        else:
            process_result = build_process(result.canonical, use_llm=process_llm_fill_enabled())
            process_payload, process_metadata = process_result.to_dict(), process_result.metadata
        process_key = make_gen_key("process", [recipe_ref], generator={"id": "standard-process-builder", "version": self.process_version}, schema={"name": "standard-process", "version": "V1.2"}, params={}, config_digest=None)
        process_provenance = Provenance("standard-process-builder", self.process_version, metadata=process_metadata)
        process_ref = self.repository.put("process", process_payload, natural_keys={"recipe_id": recipe_id}, provenance=process_provenance, gen_key=process_key)
        self.repository.add_edge(recipe_ref, process_ref, "recipe_to_process")
        self.repository.record_attempt(process_key, "process", True)
        return AssetDecision("MISS", recipe_id, recipe_ref, process_ref, "compiled and persisted")

    def check(self, recipe_id: str, *, canonical: dict[str, Any] | None = None) -> AssetDecision:
        existing = self.repository.latest_for_recipe(recipe_id)
        recipe = existing["recipe"]
        process = existing["process"]
        if recipe is None:
            return AssetDecision("MISS", recipe_id, reason="recipe asset absent")
        if recipe.revision.status != "valid" or (process is not None and process.revision.status != "valid"):
            return AssetDecision("legacy", recipe_id, reason="历史资产可查询，来源或生成代际尚未核验")
        if process is None:
            return AssetDecision("STALE", recipe_id, recipe=AssetRef("recipe", recipe.asset_id, recipe.revision.revision, recipe.revision.content_hash, recipe.revision.semantic_fingerprint), reason="process asset absent")
        recipe_ref = AssetRef("recipe", recipe.asset_id, recipe.revision.revision, recipe.revision.content_hash, recipe.revision.semantic_fingerprint)
        process_ref = AssetRef("process", process.asset_id, process.revision.revision, process.revision.content_hash, process.revision.semantic_fingerprint)
        expected = make_gen_key("process", [recipe_ref], generator={"id": "standard-process-builder", "version": self.process_version}, schema={"name": "standard-process", "version": "V1.2"}, params={}, config_digest=None)
        if process.revision.gen_key == expected:
            return AssetDecision("HIT", recipe_id, recipe_ref, process_ref, "valid recipe and process match")
        return AssetDecision("STALE", recipe_id, recipe_ref, process_ref, "process generation key changed")

    def get_layers(self, recipe_id: str) -> dict[str, dict[str, Any] | None]:
        existing = self.repository.latest_for_recipe(recipe_id)
        recipe = existing["recipe"].payload if existing["recipe"] else None
        return {
            "raw": recipe.get("raw") if recipe else None,
            "refined": self._current_refined(recipe_id, recipe),
            "canonical": recipe.get("canonical") if recipe else None,
            "process": existing["process"].payload if existing["process"] else None,
        }

    def _current_refined(self, recipe_id, recipe):
        from cook_data_core.refinement import head
        saved = head(self.repository, recipe_id)
        return saved['value'] if saved else recipe.get('refined') if recipe else None

    def list_recipes(self, query: str = "", *, include_legacy: bool = True) -> list[dict[str, Any]]:
        sql = "SELECT natural_keys FROM assets WHERE asset_kind='recipe'"
        if not include_legacy:
            # Filter the latest lifecycle in SQLite before loading legacy blobs or checking freshness.
            sql += " AND (SELECT status FROM revisions WHERE revisions.asset_id=assets.asset_id ORDER BY revision DESC LIMIT 1) != 'legacy'"
        rows = self.repository.connection.execute(sql + " ORDER BY created_at DESC").fetchall()
        result = []
        for row in rows:
            keys = json.loads(row["natural_keys"])
            if keys.get("source_variant"):
                continue
            recipe_id = keys["recipe_id"]
            recipe = self.repository.latest_for_recipe(recipe_id)["recipe"]
            name = recipe.payload.get("name", recipe_id)
            if query.casefold() not in f"{recipe_id} {name}".casefold():
                continue
            decision = self.check(recipe_id)
            result.append({"recipe_id": recipe_id, "name": name, "status": decision.status,
                           "reason": decision.reason, "url": f"/api/recipes/{recipe_id}"})
        return result

    def ensure_process(self, recipe_id: str) -> dict[str, Any]:
        decision = self.check(recipe_id)
        if decision.status == "MISS":
            return {"status": "missing", "recipe_id": recipe_id, "message": decision.reason}
        if decision.status == "legacy":
            return {"status": "legacy", "recipe_id": recipe_id, "process": self.get_layers(recipe_id)["process"],
                    "reused": self.get_layers(recipe_id)["process"] is not None,
                    "message": "读取历史工艺；未重新生成，需核验后才能用于设备工艺生成"}
        if decision.status != "HIT":
            current = self.repository.latest_for_recipe(recipe_id)
            canonical = canonical_from_dict(current["recipe"].payload["canonical"])
            generated = build_process(canonical, use_llm=process_llm_fill_enabled())
            key = make_gen_key("process", [decision.recipe], generator={"id": "standard-process-builder", "version": self.process_version},
                               schema={"name": "standard-process", "version": "V1.2"}, params={}, config_digest=None)
            ref = self.repository.put("process", generated.to_dict(), natural_keys={"recipe_id": recipe_id},
                                      provenance=Provenance("standard-process-builder", self.process_version, metadata=generated.metadata), gen_key=key)
            self.repository.add_edge(decision.recipe, ref, "recipe_to_process")
        return {"recipe_id": recipe_id, "status": "HIT" if decision.status == "HIT" else "MISS",
                "process": self.get_layers(recipe_id)["process"], "url": f"/api/recipes/{recipe_id}/process"}

    def asset_versions(self, recipe_id: str) -> list[dict[str, Any]]:
        result = []
        for kind in ("recipe", "process", "artifact"):
            for ref in self.repository.find_by_natural_key(kind, "recipe_id", recipe_id):
                for version in self.repository.revisions(kind, ref.asset_id):
                    envelope = self.repository.get(kind, ref.asset_id, version.revision)
                    result.append({**asdict(version), "status": envelope.revision.status,
                                   "category": envelope.payload.get("category") or envelope.natural_keys.get("category") or kind,
                                   "natural_keys": envelope.natural_keys, "provenance": asdict(envelope.provenance),
                                   "url": f"/api/assets/{kind}/{ref.asset_id}?revision={version.revision}"})
        return result

    def read_asset(self, kind: str, asset_id: str, revision: int | None = None) -> dict[str, Any]:
        if kind not in {"recipe", "process", "artifact", "refined"}:
            raise ValueError("unsupported downloadable asset kind")
        envelope = self.repository.get(kind, asset_id, revision)
        return {"asset_id": envelope.asset_id, "revision": envelope.revision.revision, "payload": envelope.payload}
