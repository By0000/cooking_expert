# PHASE V2-1

## Scope

建立全新的 V2-1 工程骨架、core/config/secrets 基础、边界测试、Standard Process V1.2 冻结键契约，以及 A1.3 的 canonical、asset envelope、Repository Protocol 和 Registry DDL。只写入 `D:\work\cook-code-v2`；`D:\work\cooking-code` 仅作为只读设计和 Golden Master 来源。未迁移正式业务实现，未进入 V2-2。

## Outcome

**Implementation handoff state: HOLD.** At that point, editable install and installed console-script verification were blocked by the execution environment. GPT later completed the final Gate Review and granted an environment waiver; see the final disposition at the end of this log.

## G1 Gate Results

| Gate | Result | Evidence |
| --- | --- | --- |
| Python project skeleton / `pip install -e .` | **PASS WITH ENVIRONMENT WAIVER** | `pyproject.toml` 已建立且 packaging 配置解析通过；editable install 未验证，因为执行环境拒绝创建临时 wheel/build 目录。 |
| `cooking-api --help` / `cooking-ops --help` | **PASS WITH ENVIRONMENT WAIVER** | 两个 console entry point 已定义；module-level help 已验证。安装后的正式命令未验证，纳入环境 waiver。 |
| Core / missing-secret diagnostics | PASS | `tests/unit/test_core.py` 覆盖四份 TOML、未配置外部数据路径失败、缺少密钥时只报字段名。 |
| Config / secrets skeleton | PASS | app/LLM/graph/device TOML、`.env.example`、`secrets.toml.example` 均建立，敏感值为空；扫描非空凭据形态 0 命中；未读取旧凭据文件。 |
| Boundary tests B-01…B-08 | PASS | `python -m pytest -p no:cacheprovider tests/boundary tests/unit -q`：28 passed。 |
| No destructive API routes | PASS | API 仅有 `--help` 占位；无 DELETE/clear/switch 路由。 |
| Git data rules | PASS | `git check-ignore --no-index -q data/dataset.manifest.json` 判为未忽略；`data/canonical/x.json` 判为忽略。 |
| Dataset manifest | PASS | `data/` 只有 `dataset.manifest.json`；未放入语料；未配置 `CULINARY_DATASET_ROOT` 时明确报错。 |
| `sys.path` / `parents[N]` in `src/` | PASS | `tests/boundary/test_imports.py` 检查源码零命中。 |
| Long prompt literals | PASS | 源码静态测试确认非配置目录中没有超过 200 字符的字符串常量。 |
| Large corpus check | PASS | `src/`, `config/`, `data/`, `tests/`, `docs/` 中大于 50 MB 文件数为 0。 |
| Audit import side effects | PASS | `cooking.core.audit` 仅构造事件数据；导入不创建文件或数据库。 |

## G1-10 Results

**PASS — 29 tests total, including all A1.3 checks.**

- Canonical output is stable, key-order independent, UTF-8 with unescaped Chinese; `cooking.golden.canonicalize is cooking.infra.canonical.canonicalize`.
- Rename case: `content_hash` changes while recipe `semantic_fingerprint` stays unchanged; process exclusion set exactly matches `{dish_id, recipe_name, source_graph_ref}`; new business fields participate by default.
- `effective_fingerprint` explicitly selects semantic fingerprints for recipe/process and content hashes for device/video; missing required values raise `MissingEffectiveFingerprint`, with no fallback.
- `make_gen_key` hashes only sorted `{kind, asset_id, effective_fingerprint}` upstream identities plus generator/schema/params/config digest; revision and raw content hash do not independently affect the key. Tests prove a Recipe revision/content hash change with stable semantics leaves the key unchanged, while Device content changes alter it.
- Empty SQLite accepts all seven frozen tables; `PRAGMA integrity_check` returns `ok`; semantic index exists; `graph_projections` exists; `process_to_graph` is excluded by the edge CHECK constraint.
- Domain asset definitions/protocols import no Infra modules. Standard Process `V1_2_KEYS` matches the frozen V1.2 sample; adding `asset_id` is rejected.

## Golden Master / Baseline

Copied only the frozen test fixtures from the read-only project. Verified all 204 manifest entries: each file exists and its byte count and SHA-256 match; the copied baseline contains exactly 204 listed files. No compiler or other formal business implementation was copied.

## Files Added

- Project packaging/docs: `pyproject.toml`, `README.md`, `.gitignore`, `.env.example`, `secrets.toml.example`.
- Non-sensitive config: `config/{app,llm,graph,devices}.toml`, prompt directory placeholder.
- Core: config, secrets, paths, logging, errors, IDs, hashing and audit foundations.
- A1.3: `infra/canonical.py`, asset envelope/effective fingerprint, repository Protocols, seven-table `schema.sql`.
- V1.2 contract and non-destructive CLI help entry points.
- Boundary/unit tests and the frozen Golden Master baseline (204 manifest-listed files).
- `data/dataset.manifest.json` only; no actual dataset files.

## Deferred / Blocked

- Editable installation and installed console command verification remain unverified under the GPT-approved environment waiver. Complete these checks later in a normal Windows user environment or CI.
- SQLite Repository, BlobStore, HIT/MISS/STALE orchestration, Compiler, Standard Process generation, Graph/Neo4j, device adapters, migration, frontend, GM-05 and V2-2 remain unimplemented as authorized.
- V2-2 was outside this closure task and was not started.

## Rollback

No files in `D:\work\cooking-code` were modified. If GPT requests rollback, remove the V2-1 contents and the newly initialized Git metadata from `D:\work\cook-code-v2`; do not modify the read-only source project. Rollback has not been performed.

## V2-1 Gate Closure — 2026-12-03

Scope remained limited to the outstanding V2-1 packaging/install gate. No architecture, business boundary, test assertion, or source code was changed. The install attempt used only `.tmp/codex-gate-closure/` for `TEMP`, `TMP`, `PIP_BUILD_TRACKER`, and the install prefix.

### Installation and CLI Results

- Editable install attempted with `python -m pip install --no-cache-dir --no-build-isolation --no-deps --prefix <workspace>/.tmp/codex-gate-closure/prefix -e .`.
- **Install did not complete.** After directing the build tracker to its dedicated pre-created directory, pip failed with `WinError 5: Access is denied` while creating a random temporary directory under `.tmp/codex-gate-closure/temp` (`tmp63vph27h`). Pip then reported cleanup access denials for its ephemeral wheel/install temp directories.
- Installed `cooking-api --help`: **not verifiable**, because editable installation did not complete and no installed console scripts were produced.
- Installed `cooking-ops --help`: **not verifiable**, for the same reason. Module-level help is not counted as installed-entry-point evidence.
- Packaging configuration checks: `pyproject.toml` parses with both required script declarations, and `setuptools.config.pyprojecttoml.read_configuration(..., expand=False)` recognizes project `cooking-v2`. This does not substitute for editable installation.

### Failure Classification

- **Code failure:** none observed; final V2-1 tests remain green.
- **Packaging configuration failure:** none observed in TOML/setuptools configuration parsing; full editable build/install remains unproven because execution stopped at temp-directory creation.
- **Execution environment permission failure:** confirmed by `WinError 5` at the dedicated workspace temp path, after the dedicated build-tracker path itself was accepted.

### Final Gate Status

Final test command: `python -m pytest -p no:cacheprovider tests/boundary tests/unit -q` → **29 passed**.

**V2-1 remains HOLD.** The only open item is editable installation and verification of both installed console commands. No Gate assertion was weakened; V2-2 was not started. Await GPT's final ruling or an execution environment that permits pip to create temporary directories.

## Final GPT Gate Disposition

GPT completed the final V2-1 Gate Review and granted an environment waiver. This disposition supersedes the provisional HOLD statements above.

- **V2-1: PASS WITH ENVIRONMENT WAIVER**
- **G1: PASS** (editable-install and installed-command checks accepted with the explicit environment waiver)
- **G1-10: PASS**
- Final tests: **29 passed**
- Packaging configuration parsing: **PASS**
- Editable install: **NOT VERIFIED** — the execution environment denied creation of the temporary wheel/build directory (`WinError 5: Access is denied`). This is an environment limitation, **not a project packaging defect**.
- Installed `cooking-api --help`: **NOT VERIFIED**
- Installed `cooking-ops --help`: **NOT VERIFIED**
- Module-level help: **VERIFIED** for both entry points; this is recorded separately and is not represented as installed-command evidence.
- Follow-up: verify editable install and both installed commands in a normal Windows user environment or CI.
- No V2-2 work was performed in this closure. V2-2 authorization does not change this task's stop point.
