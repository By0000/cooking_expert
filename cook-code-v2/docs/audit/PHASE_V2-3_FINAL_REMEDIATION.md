# PHASE V2-3 final directed remediation

Date: 2026-12-07  
Status: **HOLD**  
V2-4 / V2-4A: **NOT STARTED**

## Git traceability

- Pre-remediation HOLD rollback commit: `04ace481cb92f37d4ef874a974c372b85977c223`
- Annotated tag: `v2-3-hold` points to that rollback commit
- Remediation commit: `6e3573fb6768893c2eba09e75bafd3797fd78701`
- Old project Git history: unchanged

## Results

| Area | Status | Evidence |
| --- | --- | --- |
| Sandbox/project write configuration | PASS | New-project `.codex/config.toml` explicitly includes `D:\work\cook-code-v2`; no external policy was bypassed. |
| Secret/build/log screening | PASS | Real secrets, `.env`, build/dist/cache/log files are ignored; only templates are tracked. |
| Asset inventory | PASS | `tests/replay/asset_inventory.json`: 36 stage artifacts, 4 raw texts, 3 safe review records; downstream assets are marked generation-unknown/non-pure-Compiler. |
| Strict replay response table | PASS | Task plus input-feature matching; provenance source/hash/rule; fail-closed ambiguity/exhaustion/unexpected-call behavior; deterministic output fields excluded from matching. |
| Full ten-case old/new replay | NOT VERIFIED | Approved ordered historical LLM response sequences are absent. No derived response is labeled historical. No network baseline was invented. |
| Historical-stage replay statistic | NOT VERIFIED | 0 PASS, 8 NOT VERIFIED. |
| Synthetic contract statistic | PASS | 2 PASS: abnormal structured input produces an explainable schema error; malformed LLM JSON exhausts retries with `LLMJsonError`. |
| `depends_on` self-loop repair | PASS | Producer identity includes abstract/step/order; only prior same-abstract producers create edges; cross-abstract relationships produce diagnostics; self-loop/cycle tests pass. |
| Provenance identity | PASS | Full compile, refined resume, and review resume retain the same original `source_hash`; refined/review resume fails clearly when source provenance is absent. |
| Lifecycle field preservation | PASS | Standardized/refined/structured dataclass roundtrips retain unknown business fields; missing quantity remains `null`, not invented. |
| CWD-independent configuration | PASS | Config root is found from an explicit project marker or `COOKING_PROJECT_ROOT`; missing configuration raises `ConfigurationError`. |
| SSE evidence scope | PASS | Encoder-only and real Compiler/FakeProvider integration suites use distinct pytest evidence markers. |
| Golden integrity | PASS | Frozen Golden files and the 204-file manifest were not modified; integrity tests pass. |
| Wheel and isolated import | PASS | Clean wheel built; 17 prompts included; isolated target install and non-project-CWD import/config load passed with explicit project root. |
| API/CLI implementation | DEFERRED | Entry-point metadata exists, but placeholder API/ops programs are not claimed as implemented services. |
| 120s stage / 600s recipe deadlines | DEFERRED | Values remain future limits; enforcement belongs to a later application orchestration Gate. |

## Dependency differences

Before the fix, the inherited global StatePool stored only a local step ID. A producer such as `other_abstract/s0` could collide with the current abstract's `s0`, producing a self-loop or false in-group dependency. The frozen corpus contains 19 such historical self-loops.

After the fix:

1. same-abstract, earlier producer: dependency retained;
2. same-abstract current/future producer: dependency rejected and diagnosed;
3. cross-abstract producer: no fake local edge; `cross_abstract_dependency_unexpressed` records the unexpressed relation;
4. self-loop/cycle: validation error;
5. Canonical direction remains dependent to prerequisite.

The business difference is limited to `depends_on` plus the new internal dependency diagnostic for affected cases. Step text, states, actions, times, tags, phases, and Golden artifacts are not rewritten.

## Golden generation notes

`tests/replay/golden_analysis.json` records 53 frozen artifacts, 46 files whose phase name/description differs from current constants, 19 self-loops, and 8 intermediate/output hash mismatches. These mean “different from the current code generation”; no unsupported date claim is made. See `docs/audit/GOLDEN_GENERATION_NOTES.md`.

## Verification

- Full suite: **139 passed**
- `python -m compileall -q src tests scripts`: PASS
- Runtime dependency declaration check: PASS (`httpx, jsonschema`)
- Clean wheel: PASS
- Isolated install / different-CWD import / 17 prompt resources: PASS
- Real LLM/network/Neo4j: NOT USED

## Remaining gate state

V2-3 remains **HOLD** because the ten-case historical differential replay is not complete. The missing evidence is an approved set of raw/stage inputs with ordered fixed response semantics sufficient to execute both old and V2 boundaries. V2-4 and later phases remain unauthorized.
