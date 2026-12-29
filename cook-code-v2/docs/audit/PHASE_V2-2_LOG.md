# PHASE V2-2 — Canonical Recipe IR

## Scope

Implemented the formal V2 lifecycle data models and Canonical Recipe IR in `D:\work\cook-code-v2`, following the read-only architecture/implementation references. `D:\work\cooking-code` was not modified. No compiler pipeline, adapters, graph integration, asset storage, or bulk legacy code was migrated. The only transformation added is the pure StructuredRecipe → CanonicalRecipe mapping required to establish the IR and prove its frozen legacy projection.

## Deliverables

- Eight lifecycle dataclasses: Draft, Standardized, Refined, Structured, Canonical, Standard Process IR, Artifact, and Diagnostic; supporting typed recipe substructures are in `src/cooking/cdm/types.py`.
- Eight JSON Schemas under `src/cooking/cdm/schemas/`, each with a positive and negative contract example.
- `cooking.compiler.canonicalize.to_canonical(structured, provenance)` builds deterministic `step_index`, promotes group-scoped `depends_on` into edges, preserves structured maps, assigns `generic` when legacy `device_type` is absent, and performs no I/O.
- `cooking.cdm.legacy.to_legacy_final_json()` removes all Canonical-only fields and preserves the original legacy object shape.
- Cross-field validation for phase ordinals, recipe/abstract keys, step-index coverage, group-local dependencies, and edge endpoints.
- Historical StructuredRecipe schema and Canonical round-trip coverage for all 53 frozen GM-01 fixtures; this is not Compiler end-to-end output equivalence.

## Verification

- `python -m pytest -p no:cacheprovider -q` → **37 passed**.
- GM-01 historical artifact round-trip: **53/53** frozen StructuredRecipe fixtures pass `to_canonical → to_legacy_final_json` deep equality. These are post-Compiler historical artifacts (46 include `device_type`), so they do not prove Compiler output equivalence and do not authorize Compiler to emit device mapping fields.
- All eight JSON Schemas pass Draft 2020-12 schema checks and have passing valid/invalid instance tests; Structured and Canonical schemas also validate all 53 GM-01 inputs/projections.
- Canonical model conversion does not mutate source input; cross-abstract dependencies are rejected; dependencies remain scoped to their abstract.
- Standard Process V1.2 remains frozen: this phase adds a CDM schema representation but does not modify the V1.2 payload contract or builder.

## Decisions / Assumptions

- Canonical step sequence `seq` is global, deterministic, zero-based, ordered by phase ordinal, abstract index, then source step order.
- A `depends_on` edge is serialized from the dependent step to its prerequisite (`from` dependent, `to` prerequisite); the architecture defines the fields and scope but does not separately spell out edge direction.
- Legacy structured fixtures without `device_type` map to `device_profile="generic"`; projection omits `device_type` for that profile so all seven missing-field fixtures round-trip exactly. The frozen corpus has no explicit legacy `device_type="generic"` values.
- `source_ref` remains empty when absent from the legacy structured input; it is carried through when supplied. Provenance is an explicit argument to avoid fabricating compiler provenance.
- Device Artifact payload remains opaque inside a typed envelope; device-specific artifact production is not part of V2-2.

## Deferred / Not Started

Recipe Compiler stages, LLM calls, process building, GM-05, Repository/BlobStore implementation, HIT/MISS/STALE orchestration, Neo4j, device adapters, data migration, frontend, and V2-3 remain unimplemented. This phase does not copy or adapt their legacy business code.

## Rollback

V2-2 changes are confined to `D:\work\cook-code-v2`. Revert the new CDM/compiler canonicalization files, eight schemas, contract tests, and this log to roll back this phase. Preserve V2-1 foundation and Golden Master baseline; do not change `D:\work\cooking-code`.
