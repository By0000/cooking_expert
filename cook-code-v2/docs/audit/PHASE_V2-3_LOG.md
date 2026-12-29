# PHASE V2-3 — Recipe Compiler Migration

## Scope and outcome

Migrated the mature Recipe Compiler stage algorithms into `D:\work\cook-code-v2` behind the V2 package boundary. The old project at `D:\work\cooking-code` was read-only and was not modified. Structure algorithms and validation rules were copied with import/path adaptation only; no algorithm optimization was performed. The pipeline now returns an in-memory `CompileResult` and does not persist artifacts, review records, or failed records. Standard Process, devices, graph/Neo4j, Asset Registry, Hot Start, and V2-4 work remain out of scope.

**V2-3 status: HOLD.** Independent-review remediation is implemented and the available regression gates pass. GM-01b remains NOT VERIFIED because the ten replay inputs and fixed response recordings cannot be recovered from the safe historical assets inspected. Git traceability and a completed wheel build are also blocked by execution-environment write restrictions. No live LLM calls or synthetic responses were represented as historical.

## G3 gate results

| Gate | Result | Evidence |
| --- | --- | --- |
| Compiler adapters, standardize, refine, structure, validation, review handoffs | PASS for migrated code | 72 compiler legacy/recovery/integration tests pass, including the 49 pre-remediation migration tests and six restored StatePool assertions; original business assertions remain retained except integration tests now assert returned V2 results instead of files written by the legacy runner. |
| Structure semantics | PASS for migrated unit corpus | Legacy phase, abstract grouping, state-pool, and step-graph tests pass unchanged in expected business outcomes. The only canonical adapter maps the output to V2 CDM; canonical `depends_on` stays dependent-step → prerequisite-step. |
| Validation remains pure | PASS | Validation module has no LLM calls; migrated validation tests pass. |
| Review / failed branches | PASS for V2 result handoff | Tests assert `pending_review` and `failed` results and payloads. The legacy filesystem queue tests are not carried forward because they assert persistence inside Compiler; their persistence responsibility belongs to a future application layer. |
| Compiler import boundaries | PASS | Existing B-01…B-08 tests pass; static source check confirms no Compiler imports of devices, graph/Neo4j, FastAPI, or Registry implementation. No `sys.path` injection or `parents[N]` root inference was introduced. |
| Lifecycle model boundaries | PASS | `StandardizedRecipe`, `RefinedRecipe`, and `StructuredRecipe` are now used at validated pipeline boundaries through explicit CDM conversion helpers; invalid structured data reaches validation/review before strict type conversion. |
| Review/refined recovery | PASS | Pure `resume_from_review`, `prepare_refined_recipe`, and `run_from_refined` entry points have tests for successful/human-edited recovery, invalid re-review, no repeated earlier stages, and no review persistence. |
| Failure context | PASS | Stage-specific failure payloads preserve safe source/type, draft, standardized/refined recipe, or structured data; credential-shaped strings are redacted. |
| LLM Gateway/provider abstraction | PASS for local contract | Gateway has injectable providers and OpenAI-compatible / Anthropic protocol providers. It accepts the V2 secret template shape; unit tests use fake providers and missing config/key fails closed. No test depends on network and no legacy secrets/settings were read. |
| Compiler → Gateway runtime wiring | PASS with test providers | Full compiler tests use a real `LLMGateway` with task routing and injected `FakeProvider`s; `httpx.post` is set to fail if reached. This is deterministic test-provider execution, not an LLM run. |
| External prompts and content diff | PASS for 17 migrated prompt bodies | Every migrated standardize, refine classifier/task/system, and structure system/user prompt body matches the old UTF-8 literal/template SHA-256. `tests/golden/prompt-migration.sha256.json` freezes the comparison hashes; unit tests verify current files against them. |
| V2 Core SSE v1 wiring | PASS with test providers | Actual `compile_recipe` progress callbacks are streamed through the SSE generator. Terminals are distinct: `complete`, `review_required`, and `error`. Concurrency is bounded by `app.toml`. This contract is explicitly not called 5001-compatible. |
| Legacy 5001 wire compatibility | NOT VERIFIED / NOT CLAIMED | Old client consumes `total_steps`/`recipe_name`, legacy progress data, and legacy complete shape; V2 emits its own versioned fields. The consumer is not migrated in this phase. |
| GM-01 (V2-2) | PASS — historical artifact/IR round-trip only | 53/53 frozen StructuredRecipe artifacts pass schema/Canonical round-trip checks. Forty-six contain downstream `device_type`; these fixtures do not prove Compiler end-to-end reproduction and do not authorize Compiler to emit device fields. |
| V2-0 manifest integrity | PASS | Tests verify all 204 files, bytes, SHA-256 values, 47-device dish manifest hash, and all 47 source graph hashes without modifying the baseline. |
| Full test suite | PASS | Final rerun: `python -m pytest -p no:cacheprovider -p no:tmpdir tests -q` → **125 passed**. `python -m compileall -q src tests scripts` and `python scripts/check_runtime_dependencies.py` passed. |
| GM-01b, 10 replay fixtures | NOT VERIFIED / BLOCKED | Historical inventory found an empty intermediate directory, no usable refined records, three review records without response sequences, and one standalone malformed-response fixture without its paired input or complete compiler response sequence. Ten per-category outcomes and evidence are listed in `PHASE_V2-3_REMEDIATION.md`. No live or invented response baseline was used. |
| Git snapshot / tag | BLOCKED | Initial `git add` failed with access denied creating `.git/index.lock`; no commit or tag was created. |
| Wheel build | NOT VERIFIED | Packaging metadata and setuptools staging include `jsonschema` and all 17 prompt resources, but pip tracker and final wheel temp-file creation failed with `PermissionError` in the execution environment. This is not classified as a project packaging defect. |

## GM-01b limitation

The architecture's S7 list names ten categories and identifies recorded responses under `data/fixtures/llm/`. The project has a portable sample manifest, an abnormal-input sample, 53 downstream historical structured artifacts, three historical review payloads, and one standalone malformed-response fixture copied byte-for-byte from the old V2-0 test tree. The inspected old Compiler data area had an empty intermediate placeholder and no usable refined assets. The review payloads and malformed response are not paired input/response sequences. The old Compiler tests use programmable handlers, not sample-tied recordings. Creating new outputs now would manufacture a baseline and would not prove historical equivalence. Therefore:

- GM-01b result: **NOT RUN / BLOCKED**, not PASS.
- 10-sample output field-by-field comparison: **NOT VERIFIED**.
- Legacy-vs-V2 SSE payload comparison on the 10 samples: **NOT VERIFIED**.
- No real LLM/network calls were made.

## Prompt diff

The 17 prompt bodies/templates covered by the migration were extracted from the read-only `20260707-cooking-v3/Auto_Recipe` modules before relocation and compared by SHA-256. All 17 hashes still match exactly. Runtime prompt loading uses `importlib.resources` from `src/cooking/compiler/prompts/`; wheel staging copied all 17 resources. Prompt bytes are unchanged. Runtime configuration/data/secrets remain separate from packaged read-only prompt resources.

## Files added or changed

- `src/cooking/compiler/`: adapters, compiler stage entry points, standardize/refine/structure/validation logic, canonicalization adapter, pure pipeline/finalizer, and in-memory review/failed handoff records.
- `src/cooking/llm/`: gateway, result/protocol abstractions, OpenAI-compatible and Anthropic providers, and gateway error types.
- `src/cooking/apps/api/sse.py`: framework-independent SSE event generator.
- `src/cooking/compiler/prompts/`: packaged prompt resources; `config/llm.toml` remains a secret-free template.
- `src/cooking/cdm/lifecycle.py`: explicit typed lifecycle conversions for standardized, refined, and structured compiler stages.
- `scripts/check_runtime_dependencies.py`: reproducible AST-based runtime dependency declaration check.
- `docs/contracts/V2_CORE_SSE_V1.md`, `docs/configuration.md`: versioned SSE contract and active/deferred config boundary.
- `tests/compiler_legacy/`: migrated legacy compiler tests plus V2 branch and SSE contract tests.
- `tests/unit/test_llm_gateway.py`: gateway injection, missing-secret, and prompt-hash checks.
- `tests/contract/test_canonical_recipe_roundtrip.py`: frozen canonical edge direction test.
- `tests/golden/prompt-migration.sha256.json`: prompt migration hash evidence.
- `pyproject.toml`: declares the HTTP client used by the provider implementation.

## Differences from the old Compiler

- Compiler module imports are namespaced under `cooking.compiler`; adapters re-export the V2 `RecipeDraft` CDM type.
- `compile_recipe()` returns a typed in-memory `CompileResult`; it does not create intermediate files or save final JSON.
- Review and failure paths return payloads for later application-layer persistence. No Agent auto-review behavior was added.
- Failure handoff retains the legacy error type/message/traceback/context and `pending_retry` status fields.
- LLM access is routed through the shared V2 Gateway; old client/config/secrets lookup is not carried over.
- Prompts are packaged read-only resources with matching frozen content hashes.
- Review resolution and refined-stage resume are pure in-memory entry points; Compiler still performs no persistence.
- Canonical conversion targets the V2 Canonical Recipe IR and preserves `depends_on` edge direction as dependent → prerequisite.
- GM-01b equality and real old/new SSE payload parity remain unverified because recorded fixture inputs/responses are missing.

## Deferred / blocked

- **Blocking G3:** obtain/recover approved frozen GM-01b raw inputs and recorded LLM responses for all ten samples, pin the legacy source at `1ab9820f3c4a076138c95c8bfb3c6e621d38ac5b`, then run old and V2 implementations with identical recordings and compare field-level outputs/status/error/review and SSE payloads.
- Stage/recipe deadlines are declared as `future_limits` only and are not enforced; HTTP timeout, retry limit, and SSE concurrency are active. Deadline enforcement belongs to a future application orchestration gate.
- Git snapshot/tag and actual wheel creation must be retried in an environment with writable `.git` and build temporary directories. Neither failure is classified as a source defect.
- Legacy file-queue persistence tests are deferred to a future application/repository layer; V2 Compiler returns the corresponding review/failed data only.
- No V2-4, Standard Process generation, device integration, graph integration, registry implementation, asset migration, or frontend work was started.

## Rollback

The prior V2-3 rollback list is superseded by this remediation. Because the environment denied writing `.git/index.lock`, there is no commit-based rollback point. Do not delete broad directories or revert V2-1/V2-2 assets. After Git becomes writable, first snapshot the current HOLD state; until then any rollback must be a file-by-file review against this log and the independent review. Do not modify `D:\work\cooking-code`.

## Stop point

V2-3 remains **HOLD** pending GM-01b, initial Git snapshot/tag, and actual wheel-build verification. Do not start V2-4 without DeepSeek re-review and a separate GPT Gate decision.
