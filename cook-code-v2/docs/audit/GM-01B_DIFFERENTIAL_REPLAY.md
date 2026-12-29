# GM-01b Differential Replay Baseline (pre self-loop remediation)

Date: 2026-12-07  
Baseline commit: `04ace481cb92f37d4ef874a974c372b85977c223` (`v2-3-hold`)

## Scope and safety

This report freezes the compatibility evidence before changing V2 dependency generation. Only safe business assets under the read-only old project were inspected. No old Git history was changed, no secrets/settings/local-secrets files or sensitive logs were read, and no real LLM, network, Neo4j, or old-project write was used.

The inventory is recorded in `tests/replay/asset_inventory.json`. It contains 36 stage artifacts (9 dishes x 4 stages), 4 raw text inputs, 3 safe review payloads, and 53 downstream graph files. The downstream graph/device files are inventory-only evidence: they are not asserted to be the same generation as `04_structured.json` and are not treated as pure Compiler outputs.

## Replay framework

`tests/replay/response_table.py` provides a finite task/feature response table. It records `provenance.kind`, source file, source hash, and conversion rule for derived responses. It fails closed on unexpected task/features, response exhaustion, and unused entries. Feature normalization excludes `depends_on`, generated step IDs, validation diagnostics, and graph edges, so deterministic algorithm outputs cannot become fake LLM inputs.

The inspected historical assets do not contain complete raw-input plus ordered LLM-response sequences. Therefore no entry is labeled `historical_llm_response`. A stage artifact may be used only as `derived_from_recorded_stage_artifact`, with the missing response boundary explicitly reported.

## Ten scenarios (baseline)

| Scenario | Evidence kind | Result | Gap / business assertion |
| --- | --- | --- | --- |
| ordinary-recipe | derived_from_recorded_stage_artifact | NOT VERIFIED | Stage lineage exists; no fixed LLM sequence for adapt through structure. |
| missing-temperature | derived_from_recorded_stage_artifact | NOT VERIFIED | Historical stage output exists; no paired response sequence. |
| missing-time | derived_from_recorded_stage_artifact | NOT VERIFIED | Historical stage output exists; no paired response sequence. |
| missing-quantity | derived_from_recorded_stage_artifact | NOT VERIFIED | Must preserve an ingredient/state node without inventing amount; full replay input is absent. |
| missing-shape | derived_from_recorded_stage_artifact | NOT VERIFIED | Historical stage output exists; no paired response sequence. |
| multi-step | derived_from_recorded_stage_artifact | NOT VERIFIED | Multi-group structure exists; exact LLM call ordering is absent. |
| no-refinement-needed | derived_from_recorded_stage_artifact | NOT VERIFIED | No recorded zero-call classifier sequence is available. |
| abnormal-input | synthetic_contract_case | NOT VERIFIED (baseline) | Baseline fixture existed but lacked a stable assertion; remediation adds an explicit validation-error contract. |
| llm-malformed-response | synthetic_contract_case | PASS (parser contract only) | Truncated JSON is rejected by `LLMJsonError`; it is not a historical Compiler replay. |
| historical-real-sample | derived_from_recorded_stage_artifact | NOT VERIFIED | Review/output evidence is not a paired raw-input/response recording. |

The baseline intentionally does not call the old or V2 network clients. The V2 FakeProvider integration path is covered by the existing Compiler suite, but ten end-to-end old/new comparisons remain `NOT VERIFIED` until approved fixed response sequences exist.

## Pre-fix dependency compatibility evidence

The frozen 53 historical structured artifacts contain 19 `depends_on` self-loops. They are retained unchanged. Current V2 structure generation inherited the same local `s0` collision risk: the global StatePool stores a bare step ID and can resolve a producer from another abstract group as if it belonged to the current group. The full pre-fix comparison is therefore `NOT VERIFIED`; this is recorded as a known inherited defect, not silently accepted as an equivalence result.

The next remediation changes only V2 generation and validation. It must report the exact affected dependency fields and cases separately from replay compatibility, without modifying any Golden file or the 204-file manifest.

## Post-fix correctness scope

V2 now keys state producers by abstract identity, local step ID, and local order. Only a producer in the same abstract and earlier than the current step can become a `depends_on` edge. Cross-abstract state reuse emits `cross_abstract_dependency_unexpressed` instead of fabricating an in-group edge. Self-loops and cycles are validation errors. Canonical edge direction remains dependent to prerequisite.

Historical replay statistics remain separate from synthetic contract statistics: historical-stage full differential replay is NOT VERIFIED (8 cases); synthetic contract cases pass for abnormal input and malformed LLM response; frozen GM-01 remains historical artifact compatibility only, not Compiler equivalence.
