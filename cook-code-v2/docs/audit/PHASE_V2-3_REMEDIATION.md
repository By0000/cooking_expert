# V2-3 Independent Review Remediation

Date: 2026-12-06  
Scope: review corrections and V2-3 Gate closure only. V2-4 was not started.

## Decision

**Recommended V2-3 status: HOLD.** The actionable source/test findings listed below are repaired and available checks pass. GM-01b remains **NOT VERIFIED** because approved raw/stage inputs plus fixed LLM response recordings were not found. Git traceability and an actual wheel build are blocked by execution-environment write permissions. These blockers are not being presented as code or packaging-configuration defects.

All writes were confined to `D:\work\cook-code-v2`. The old project `D:\work\cooking-code` was only read for the review, safe business assets, client contract, and Git revision; no old-project write was performed. No old Secrets, `settings.json`, `local-secrets.json`, credential-bearing logs, real LLM, real network, or Neo4j were accessed.

## Review findings

| Finding | Independent code recheck | Disposition and evidence |
|---|---|---|
| B-1: `jsonschema` missing from runtime requirements | Confirmed: `validator.py` imports it at runtime while only the test extra declared it. | **PASS / fixed.** Added `jsonschema>=4` to runtime dependencies and a repeatable AST dependency check at `scripts/check_runtime_dependencies.py`. Check reports only `httpx, jsonschema`, both declared. |
| B-2: prompt lookup depends on CWD and is not packaged | Confirmed: Compiler modules read prompts at import via `project_root()/config/prompts`. | **PASS / source fixed; wheel NOT VERIFIED.** Moved the exact 17 prompt byte sequences under `src/cooking/compiler/prompts`, switched to `importlib.resources`, declared package data, and tested import + successful FakeProvider compilation from a non-project CWD. Setuptools build staging contained all 17 resources. Final wheel creation failed on a temporary output permission error; see Packaging. |
| B-3: no Git snapshot/tag | Confirmed: no commit existed. Git identity is configured. | **BLOCKED / NOT VERIFIED.** `git add` could not create `.git/index.lock` (`Permission denied`). No commit or `v2-3-hold` tag was created; the worktree remains uncommitted. No further `.git` writes were attempted. |
| M-1: failure context loses stage inputs | Confirmed: one `except` returned an empty recipe/structured pair. | **PASS / fixed.** Adapt context keeps safe basename and input type; standardize keeps redacted draft; refine/structure keep the latest recipe; validation keeps structured data. Tests cover all five failures and credential-shaped redaction. |
| M-2: concurrency/timeouts declared but unused | Confirmed: concurrency was unbounded and provider timeout hard-coded. | **PASS for active limits; DEFERRED for compile deadlines.** `max_concurrency=2` is consumed by SSE worker admission; HTTP request timeout (60s) is consumed by real provider construction; stage/recipe targets (120s/600s) are explicitly under `future_limits` and not enforced. They are owned by a future application orchestration Gate. |
| M-3: unused `.env.example` variables | Confirmed: direct LLM/Neo4j aliases had no readers. | **PASS / fixed.** `.env.example` now lists only consumed path variables. LLM/Neo4j configuration remains in the blank `secrets.toml.example` template. `.gitignore` ignores real `.env*`, secrets TOML, and `local-secrets.json` while preserving `.env.example`. |
| M-4: no reviewed/refined resume functions | Confirmed: no in-memory continuation entry points existed. | **PASS / fixed.** Added `resume_from_review`, `prepare_refined_recipe`, and `run_from_refined`; there is no Compiler persistence. Tests cover successful resume, human edits, invalid re-review, unresolved status, and skipping standardize/refine on refined resume. |
| M-5: lifecycle dataclasses unused | Confirmed: middle pipeline stages were raw dicts. | **PASS / fixed.** `cdm/lifecycle.py` adds explicit Standardized/Refined/Structured dataclass conversions at validated boundaries while leaving mature stage algorithms dict-based. Validation errors are handed to review before typed conversion, preserving existing business branching. |
| M-6: dead review/failed directory constants | Confirmed: `REVIEW_DIR` and `FAILED_DIR` were unused and contradicted no-persistence policy. | **PASS / fixed.** Removed `compiler/settings.py`; Compiler continues to return in-memory payloads only. |
| M-7: V2-0 manifests not checked | Confirmed: no tests consumed either manifest. | **PASS / fixed.** Added integrity tests for all 204 files (count, aggregate bytes, per-file size/hash), the frozen 47-dish manifest hash, and each of 47 compiler source graph hashes. No baseline file was changed. |
| M-8: retry setting not read | Confirmed: retry count defaulted to a literal. | **PASS / fixed.** `limits.max_llm_retry=2` is read and passed through full, prepare-refined, and refined-resume JSON stages. |
| StatePool six old assertions missing | Confirmed: source behavior was intact but four behaviors had no direct regression protection. | **PASS / fixed.** Restored all six dedicated tests: origin/unknown producer, producer registration, last same-name producer wins, category fallback, and known origin names. |
| SSE called 5001-compatible; pending review mapped to error | Confirmed: old client fields differ; review was emitted as `error`. | **PASS / contract corrected; old client migration DEFERRED.** Added version `v2-core-sse/1`; `review_required` is distinct from `error`. Real Compiler callbacks are connected to progress events. Actual old `CulinaryMaster/src/services/internalApiClient.ts` reads `total_steps`/`recipe_name`, forwards legacy progress, maps legacy complete into a refined recipe, and throws on `error`; it has no review event. V2 does not fabricate those fields/results and is not claimed wire-compatible. Consumer migration/retirement requires a later gate. |
| Compiler/Gateway and SSE tests bypassed real wiring | Confirmed: previous Compiler tests patched the Gateway call sites. | **PASS / fixed with deterministic providers.** New tests route tasks through a real `LLMGateway` with injected `FakeProvider`s, compile to Canonical Recipe, assert actual stage progress and SSE success/review/error terminals, and make `httpx.post` fail if called. This is test-provider evidence, not a real LLM execution. |
| GM-01 meaning overstated | Confirmed: the 53 fixtures are downstream historical StructuredRecipe artifacts; 46 include `device_type`. | **PASS / claim corrected.** GM-01 is described as schema/Canonical round-trip and historical artifact compatibility only, not Compiler end-to-end equivalence. Compiler is not changed to emit device fields. |
| Boundary tests for absent modules are vacuous | Confirmed: `devices`, `graph`, and `agent` packages do not exist; no real destructive API router exists. | **DEFERRED / accurately scoped.** Current Compiler/process/domain boundaries remain tested. A test explicitly records absent future packages. Device/graph/agent import boundaries and destructive API-route analysis are future constraints, not claimed current capabilities. |
| Re-export namespaces and settings cleanup | Confirmed: legacy-compatible `stages` re-export wrappers and `src/apps` vs `cooking.apps` remain. | **DEFERRED / recorded.** No broad directory refactor was performed. `compiler.settings` dead constants were removed. Namespace cleanup is not required to close current behavior and should be a separately reviewed refactor. |

## Golden Master and GM-01b

### Existing baselines

- **GM-01: PASS, 53/53.** This is schema/Canonical IR round-trip coverage over historical structured artifacts, not new Compiler output parity. The 46 post-device `device_type` fields are retained only as historical fixture data.
- **V2-0 GM-00: PASS, 204/204.** All manifest paths, byte counts, hashes, aggregate size (`1,458,308` bytes), the 47-item device list hash, and all device-listed source graph hashes verified. No Golden Master was regenerated or edited.
- **Prompts: PASS, 17/17.** Frozen SHA-256 comparisons pass after relocation; prompt bytes were not edited.

### Safe historical asset investigation

The old repository was inspected read-only at commit `1ab9820f3c4a076138c95c8bfb3c6e621d38ac5b`. Only safe compiler/business assets, source code, tests, client code, and Git metadata were accessed. The `Auto_Recipe/data/intermediate` directory contained only `.gitkeep`; no usable `refined` replay corpus was present; `review` contained three structured handoff records (one resolved), but no raw-input/LLM-response sequence. The failed-record file was not opened because it may contain tracebacks. One standalone malformed-response fixture was found in the old untracked V2-0 tree; it was copied byte-for-byte to `tests/fixtures/llm/malformed-response.json` (SHA-256 `2a212dad9179072c6232669de3645208c7df7f7d96094dd443eb2e09324017a9`) and its parser-failure behavior is tested. It has no paired source input and is not a recorded multi-stage response sequence. The old tests' programmable fake handlers are not recordings linked to the selected inputs.

### Ten sample results

| Sample | Safe evidence available | GM-01b result |
|---|---|---|
| ordinary-recipe | Downstream historical graph output only; no raw input or response sequence. | **NOT VERIFIED** |
| missing-temperature | Downstream graph output only. | **NOT VERIFIED** |
| missing-time | Downstream graph output only. | **NOT VERIFIED** |
| missing-quantity | Downstream graph output only. | **NOT VERIFIED** |
| missing-shape | Downstream graph output only. | **NOT VERIFIED** |
| multi-step | Downstream graph output only. | **NOT VERIFIED** |
| no-refinement-needed | Downstream graph output only; no zero-LLM execution recording. | **NOT VERIFIED** |
| abnormal-input | Portable abnormal input exists in V2; no frozen legacy expected result or response sequence. | **NOT VERIFIED** |
| llm-malformed-response | A byte-identical 42-byte malformed response fixture is restored and parser rejection is tested; its paired compiler input and full frozen LLM sequence are absent. | **NOT VERIFIED** |
| historical-real-sample | Historical output and one resolved review payload exist, but no paired raw input/LLM response history. | **NOT VERIFIED** |

`tests/golden/samples.json` was made portable: machine-dependent `source` resolution was replaced with informational `historical_reference` and explicit local `replay_input` / `recorded_responses` references, `replay_mode`, and status. Tests resolve only beneath `tests/`; no old-project default path is used. The one malformed response is a controlled parser-fixture unit test only, not a historical or end-to-end Compiler replay. No historical replay was run and no responses were invented. Thus the 10-sample GM-01b output comparison, failure behavior comparison, human-review behavior comparison, and legacy/V2 SSE comparison are all **NOT VERIFIED**.

## Packaging and execution environment

- **Runtime dependency declaration check: PASS.** Runtime import scan maps to declared `httpx` and `jsonschema`.
- **Prompt package-data configuration: PASS by metadata/staging inspection.** Setuptools build staging copied all 17 prompt resources; non-project CWD import and successful FakeProvider compilation pass.
- **Actual wheel creation: NOT VERIFIED.** `pip wheel --no-build-isolation --no-deps` failed creating a build-tracker file in the designated project-local temporary directory (`PermissionError`). A direct setuptools backend run copied package contents and prompt files to build staging but failed creating its final temporary wheel file (`PermissionError`). These are execution-environment permission failures, not evidence of a packaging configuration defect.
- **Editable install / installed entry points: NOT VERIFIED.** No installed `cooking-api --help` / `cooking-ops --help` evidence was produced in this remediation. Packaging scripts remain outside this review's compiler runtime checks.
- No system temp policy, ACL, pip configuration, or unknown temp data was changed or cleaned.

## Verification results

- Full test suite: `python -m pytest -p no:cacheprovider -p no:tmpdir tests -q` — **125 passed**. The tmpdir plugin was disabled because no tests require it and this environment denied pytest's temp-root cleanup; no test was skipped.
- Legacy Compiler migration tests: `tests/compiler_legacy` — **72 passed**.
- StatePool six assertions: **6 passed**.
- GM-01 canonical/legacy round-trip group: **6 tests passed**, including the loop over all 53 fixtures.
- Golden integrity and LLM Gateway unit group: **10 passed**.
- Boundary tests: **12 passed**, including present-domain constraints and explicit future-package absence.
- `python -m compileall -q src tests scripts` — **PASS**.
- `python scripts/check_runtime_dependencies.py` — **PASS** (`httpx, jsonschema`).
- No real network, LLM, Neo4j, or secrets were used.

## Git traceability

- Initial snapshot commit SHA: **NOT CREATED**.
- `v2-3-hold` tag: **NOT CREATED**.
- Remediation commit SHA: **NOT CREATED**.
- Git identity: configured; this is not the cause.
- Actual blocker: `git add` returned `fatal: Unable to create '.git/index.lock': Permission denied`.
- Worktree: branch `master`, no commits yet; all non-ignored project files remain untracked. No Git rollback point exists. The old repository was not written.

## Deferred risks and ownership

- GM-01b historical/controlled replay and exact legacy-vs-V2 comparison — V2-3 Gate; requires approved frozen inputs/responses and replay harness.
- Git initial snapshot/tag and remediation commit — engineering environment/owner must grant `.git` write capability, then independently review staged files for secrets and raw data.
- Wheel/editable install and installed CLI help — packaging verification in a normal Windows user environment or CI.
- Stage and recipe deadline enforcement — future application orchestration phase; the current synchronous Compiler does not enforce them.
- Legacy 5001 consumer migration/retirement — dedicated integration gate; no frontend/client changes in this phase.
- Persistence of review/failed payloads — future application/repository layer; Compiler deliberately stays in-memory.
- Device/graph/agent boundary tests and real API destructive-route checks — future phases when those modules/routes exist.

## Rollback

No commit/tag rollback exists because `.git` was not writable. Do not delete the current tree or revert V2-1/V2-2 assets. Once Git is writable, snapshot this HOLD state before any rollback. Until then, rollback must be a separately reviewed, file-by-file operation based on `PHASE_V2-3_LOG.md`; the old project remains strictly read-only.
