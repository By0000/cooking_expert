from __future__ import annotations

from cook_data_core.devices import BY_ID
from dataclasses import dataclass
from typing import Any

from cooking.domain.assets.envelope import AssetRef, Provenance, ProvenanceInput
from cooking.infra.asset_store import AssetStore
from cooking.infra.canonical import content_hash, make_gen_key

from .btbu import translate as translate_btbu
from .identity import identity_tag
from .errors import DeviceAdapterError
from .midea import translate as translate_midea
from .openfire import translate as translate_openfire


@dataclass(frozen=True)
class DeviceBuildDecision:
    status: str
    recipe_id: str
    device_id: str
    artifact: AssetRef | None
    payload: dict[str, Any] | None
    reason: str


def _build_execution(store: AssetStore, process: dict[str, Any], *, recipe_ref: AssetRef, device_id: str, device_spec: dict[str, Any] | None = None, record_edge: bool = True) -> DeviceBuildDecision:
    if device_id not in BY_ID:
        raise DeviceAdapterError(f"未知设备: {device_id}")
    output_type = BY_ID[device_id].adapter
    generator_version, schema_version = {"btbu": ("2.1", "1.1"), "midea": ("2.0", "1.0"), "openfire": ("1.0", "1.0")}[output_type]
    recipe_env = store.repository.get("recipe", recipe_ref.asset_id, recipe_ref.revision)
    recipe_id = recipe_env.natural_keys["recipe_id"]
    if recipe_env.natural_keys.get("source_variant") or recipe_env.revision.status != "valid":
        raise DeviceAdapterError("execution requires an active primary recipe")
    process_env = store.repository.latest_for_recipe(recipe_id)["process"]
    if process_env is None or process_env.revision.status != "valid" or process_env.revision.content_hash != content_hash(process):
        raise DeviceAdapterError("execution requires the persisted current Standard Process")
    process_ref = AssetRef("process", process_env.asset_id, process_env.revision.revision,
                           process_env.revision.content_hash, process_env.revision.semantic_fingerprint)
    params = {"device_spec": device_spec or {}}
    if output_type == "openfire" and process.get("dish_id") != recipe_id:
        raise DeviceAdapterError(f"process identity mismatch: {recipe_id}")
    with store.repository.atomic():
        if output_type == "btbu":
            store.repository.validate_identity_recipe(recipe_id)
            if process["dish_id"] != recipe_id:
                raise DeviceAdapterError(f"process identity mismatch: {recipe_id}")
            params["tag"] = identity_tag(recipe_id, repository=store.repository)
        key = make_gen_key("artifact", [recipe_ref, process_ref], generator={"id": f"device-adapter:{output_type}", "version": generator_version}, schema={"name": f"{output_type}-execution", "version": schema_version}, params=params, config_digest=None)
        existing = store.repository.find_by_gen_key(key)
        if existing is not None:
            if record_edge:
                store.repository.add_edge(process_ref, existing, "process_to_artifact")
            return DeviceBuildDecision("HIT", recipe_id, device_id, existing, store.repository.get("artifact", existing.asset_id, existing.revision).payload, "matching execution asset reused")
        payload = (translate_openfire(process, spec=device_spec) if output_type == "openfire" else
                   translate_btbu(process, spec=device_spec, tag=params["tag"]) if output_type == "btbu" else translate_midea(process, spec=device_spec))
        envelope = {"recipe_id": recipe_id, "device_id": device_id, "schema_name": f"{output_type}-execution", "schema_version": schema_version, "payload": payload}
        source = ProvenanceInput("process", process_ref.asset_id, process_ref.revision,
                                 process_ref.content_hash, process_ref.semantic_fingerprint)
        ref = store.repository.put("artifact", envelope, natural_keys={"recipe_id": envelope["recipe_id"], "device_id": device_id}, provenance=Provenance(f"device-adapter:{output_type}", generator_version, inputs=(source,), metadata={"standard_process_schema": "V1.2", "device_spec_version": generator_version}), gen_key=key)
        if output_type in {"btbu", "openfire"} and ref.revision > 1:
            for old in store.repository.revisions("artifact", ref.asset_id):
                if old.revision < ref.revision:
                    store.repository.mark_superseded(old, ref)
        if record_edge:
            store.repository.add_edge(process_ref, ref, "process_to_artifact")
        return DeviceBuildDecision("MISS", envelope["recipe_id"], device_id, ref, envelope, "execution asset generated and persisted")


def build_execution(store: AssetStore, process: dict[str, Any], *, recipe_ref: AssetRef, device_id: str, device_spec: dict[str, Any] | None = None, record_edge: bool = True) -> DeviceBuildDecision:
    if device_id != 'btbu_robot':
        return _build_execution(store, process, recipe_ref=recipe_ref, device_id=device_id,
                                device_spec=device_spec, record_edge=record_edge)
    repo = store.repository
    with repo.atomic():
        recipe = repo.get('recipe', recipe_ref.asset_id, recipe_ref.revision)
        aid = f'artifact:{recipe.natural_keys["recipe_id"]}:{device_id}'
        rev = max((r.revision for r in repo.revisions('artifact', aid)), default=0) + 1
        path = repo.blob_root / 'artifact' / aid.replace(':', '_') / f'r{rev}.json'
        targets = [p for p in (path, path.with_suffix('.tmp')) if not p.exists()]
        db = repo.connection
        # A nested caller may catch the failure; roll the allocation back locally too.
        db.execute('SAVEPOINT btbu_execution')
        try:
            result = _build_execution(store, process, recipe_ref=recipe_ref, device_id=device_id,
                                      device_spec=device_spec, record_edge=record_edge)
            db.execute('RELEASE SAVEPOINT btbu_execution')
            return result
        except BaseException:
            db.execute('ROLLBACK TO SAVEPOINT btbu_execution')
            db.execute('RELEASE SAVEPOINT btbu_execution')
            for target in targets:
                if target.exists():
                    target.unlink()
            raise


def check_execution(store: AssetStore, *, recipe_id: str, device_id: str, spec_version: str = "1") -> str:
    refs = store.repository.find_by_natural_key("artifact", "device_id", device_id)
    return "HIT" if any(ref.asset_id == f"artifact:{recipe_id}:{device_id}" for ref in refs) else "MISS"
