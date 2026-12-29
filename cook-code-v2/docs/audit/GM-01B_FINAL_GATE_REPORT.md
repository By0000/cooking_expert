# GM-01b Final Gate Report

Date: 2026-12-08  
Status: **HOLD** (V2-4 is not authorized)

## Evidence and rollback

- HOLD rollback point: `04ace481cb92f37d4ef874a974c372b85977c223`, annotated tag `v2-3-hold`.
- Remediation before this gate: `6e3573fb6768893c2eba09e75bafd3797fd78701`; documentation baseline: `56a8738`.
- Gate implementation/evidence commit: `411b0c417eb7772b467ac434b473f66e9fb9c241`. It adds the controlled replay bridge, frozen fixtures, generator regression coverage, and stage-audit checks. The following commit only records this immutable SHA in the reports.
- Post-gate evidence assertion commit: `056a2264d0ad4c1bdc0c7b99469ff53c33471a22`; it tightens the missing-temperature/time/shape scenario selectors to require observed text changes, not merely category labels.
- Old project was read-only. No old config/secrets, real LLM, network, Neo4j, old-project writes, Golden edits, or manifest edits were used.

## What was executed

The test-only bridge in `tests/replay/old_compiler.py` imports the legacy `structure` modules in isolation, replaces every legacy LLM boundary with a finite ordered response stream, and performs no legacy storage calls. The V2 side uses the real `LLMGateway` with an in-memory FakeProvider. Both sides record call order and response consumption; unexpected task/order, feature mismatch, exhaustion, and unused entries fail closed.

Responses are derived from each adjacent `03_refined.json` and `04_structured.json` pair. `03_refined` order is the index authority. Algorithm outputs (`depends_on`, generated IDs, edges, diagnostics) are excluded. Every entry is marked `derived_from_recorded_stage_artifact`, with source path, source hash, and conversion rule in the response table.

## Ten-case matrix

| Case | Fixture/provenance | Start | Old compiler | V2 | Result |
|---|---|---|---|---|---|
| ordinary-recipe | `historical-01` / historical_stage_replay; 03/04 pair | structure boundary | PASS (13 calls) | PASS (13 calls) | PASS |
| missing-temperature | `historical-02` / historical_stage_replay; refinement report contains temperature category | structure boundary | PASS (13) | PASS (13) | PASS |
| missing-time | `historical-07` / historical_stage_replay; an original step is actually rewritten by the `time` task | structure boundary | PASS (10) | PASS (10) | PASS |
| missing-quantity | `historical-05` / historical_stage_replay; null ingredient amount preserved | structure boundary | PASS (10) | PASS (10) | PASS |
| missing-shape | `historical-03` / historical_stage_replay; an original step is actually rewritten by the `shape` task | structure boundary | PASS (8) | PASS (8) | PASS |
| multi-step | `historical-07` / historical_stage_replay; 10 refined steps | structure boundary | PASS (10) | PASS (10) | PASS |
| no-refinement-needed | `historical-01` / historical_stage_replay; unchanged refinement entries | structure boundary | PASS (13) | PASS (13) | PASS |
| abnormal-input | frozen `abnormal-input/input.json` / synthetic_contract_case | external validation | NOT VERIFIED: legacy Compiler has no matching external StructuredRecipe validation entry point | PASS: explainable validation error, no TypeError | PASS (V2 contract only; compatibility N/A) |
| llm-malformed-response | frozen `llm-malformed-response/input.json` / synthetic_contract_case | JSON boundary | NOT VERIFIED: old malformed-response branch not invoked by this isolated compiler bridge | PASS: bounded retry and `LLMJsonError` | PASS (V2 contract only; compatibility NOT VERIFIED) |
| historical-real-sample | frozen resolved review payload / historical_stage_replay | review recovery | NOT VERIFIED: review is not a raw/response recording | NOT VERIFIED: recovery contract covered separately | NOT VERIFIED |

The remaining two historical dishes are also exercised by the same stage-boundary harness (`historical-06`, `historical-08`, `historical-09`); the matrix names representative fixtures for the ten semantic classes. The `青椒炒肉丝` fixture is explicitly checked to use the 03 order rather than the reordered 04 order. Every frozen response table records separate legacy/V2 request fingerprints, source and related-source hashes, field paths, conversion rule, and call count in `tests/replay/fixtures/historical-*/responses.json`.

## Counts and differences

- Historical stage-boundary differential: **9/9 PASS** for structure business content; old and V2 each consumed the same finite sequence. This proves adapt/standardize/refine were not executed by these fixtures.
- Complete old/new end-to-end (adapt through finalize): **0 PASS / NOT VERIFIED**. No complete historical raw-input plus ordered response recording is present; this is not substituted with a stage artifact.
- Synthetic contract tests: **2/2 PASS** (abnormal external validation and malformed-response exhaustion). They are not historical Compiler equivalence evidence.
- Before-fix compatibility comparison: the frozen `v2-3-hold` implementation remains the rollback comparator. Frozen old outputs contain the inherited local-ID collision/self-loop behavior; current replay records field-level differences instead of ignoring all graph fields.
- After-fix correctness: V2 generated **0 self-dependencies** and no cross-abstract local-ID collision edge. In-group valid dependencies remain local and point `dependent -> prerequisite`; cross-abstract relations produce warning diagnostics only and do not become `pending_review`.
- Approved difference inventory: 21 historical false self-loop `depends_on` entries and 2 cross-group false edges are removed by the V2 generator. All 23 exact per-fixture/abstract/step/old/new records are frozen in `tests/replay/fixtures/approved_dependency_differences.json`; no Golden or manifest file is changed.

## Provenance and scope

`source_hash` remains the original raw/file identity. Full compile, refined continuation, and review recovery preserve it. Actual stages append `ProvenanceStage` records with input/output hashes; resumed execution records only newly executed stages. No device binding is invented (`generic` remains valid), and no source reference is fabricated when absent.

Stage audit is not evidence of full historical execution: the historical stage fixtures retain their original source uncertainty. Prompt resources, Golden/204 manifest, GM-01/53 checks, and the 47-device manifest remain frozen.

## Environment and remaining gates

- Python 3.12: `153 passed`, zero collection errors; replay tests are included (not ignored). The prior third-party `tests` package shadowing is fixed by stable `replay` import.
- Python 3.13: unavailable in this environment; **NOT VERIFIED**.
- `compileall`: PASS. A fresh wheel built as `cooking_v2-0.1.0-py3-none-any.whl` (SHA-256 `09d659245fc28bc4ebbdde72168af4a88d5baba3cc58ea4bbd210b6b793fa073`), installed into `.tmp/gate-closure-isolated-20261207`, and imported from `.tmp/gate-closure-other-cwd-20261207`; all 17 packaged prompts were present.
- 53 GM-01 structured artifacts, all 204 manifest files, and 47 device golden hashes were checked by the full suite; 17 prompt body hashes were checked by the Gateway contract test. Frozen source Golden and manifests remain unchanged.
- SSE encoder-only and real Compiler integration tests remain separately marked.
- Formal API/CLI, devices, Neo4j, Agent, Asset Registry runtime, cross-abstract executable edges, and video parsing remain **DEFERRED**.
- 120-second stage and 600-second recipe limits remain configuration-only with no authorized execution entry point; **DEFERRED**.

## Final disposition

The controlled GM-01b stage-boundary gate is reproducible and passes, while complete historical end-to-end equivalence and Python 3.13 collection remain NOT VERIFIED. V2-3 therefore remains **HOLD** pending DeepSeek final differential review and GPT release.

