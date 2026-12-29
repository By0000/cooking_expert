# V2-3 Gate Closure

Date: 2026-12-08

## Decision

V2-3 remains **HOLD**. This closure performs only the authorized final gate work and stops before V2-4/V2-4A.

## Implemented

1. Python 3.12 replay import is stable even when a third-party regular `tests` package is installed. Full collection executes 152 tests without collection errors.
2. `tests/replay/fixtures/manifest.json` freezes 9 historical 03/04 stage pairs, two synthetic contract inputs, and one safe resolved review record with hashes and provenance. Per-dish ordered response tables freeze old/V2 request fingerprints, source hashes, field paths, and derived payloads.
3. `tests/replay/old_compiler.py`, `ordered_replay.py`, and `replay_harness.py` execute old and V2 structure boundaries with finite, derived responses and fail-closed call matching.
4. `test_ten_cases.py` asserts business features for all ten classes, old-before-V2 execution, the Qingjiao order rule, generator self-loop/collision safety, warning-only diagnostics, and explicit abnormal/malformed contracts.
5. Provenance stage records are appended only for stages actually run; source identity remains stable through full, refined, and review paths.

## Evidence summary

- Historical stage-boundary old/new: 9/9 PASS; business fields match after allowing only the documented dependency-diagnostic field and approved dependency repairs.
- Approved dependency field changes: 23 exact records (21 old self-loops + 2 cross-group false edges), frozen separately from business-field comparison.
- Scenario selectors for missing temperature/time/shape require an observed historical text change in the relevant refinement task, rather than treating a classifier category label as proof of missing content.
- Complete old/new E2E: 0 PASS, NOT VERIFIED because the historical corpus lacks a complete raw-input/ordered-response recording.
- Synthetic contract cases: 2/2 PASS.
- Self-loop generator regression: PASS; no generated self-loop, no fabricated cross-group local-ID edge, valid in-group direction preserved.
- Provenance stage audit: PASS for full/refined/review execution paths.
- Python 3.12: PASS (`153 passed`, no collection error). Python 3.13: NOT VERIFIED (interpreter unavailable).
- Fresh wheel: PASS; isolated target install and import from a different working directory: PASS; 17 packaged prompts present.

## Golden and asset integrity

The 53 historical structured artifacts, 204-file manifest, 17 prompt hashes, and 47-device manifest are unchanged. Historical phase-description mismatches and intermediate/output generation differences remain documentation facts, not rewritten Golden data. Historical 19 self-loops in the prior 53-artifact analysis are not silently treated as current output; the nine replayed 04 artifacts expose 21 false self-loop fields plus two cross-group false edges in the approved difference inventory.

## Not done by authorization

No formal API/CLI service, device Adapter, Neo4j graph, Agent, Asset Registry runtime, video parser, global cross-abstract dependency representation, or production timeout/concurrency enforcement was added. These remain deferred design/gate inputs. No real external service or credential was accessed.

## Commit and rollback

Implementation/evidence commit: `411b0c417eb7772b467ac434b473f66e9fb9c241`; scenario assertion follow-up: `056a2264d0ad4c1bdc0c7b99469ff53c33471a22`. The rollback tag remains `v2-3-hold` at `04ace481cb92f37d4ef874a974c372b85977c223`. The final report-recording commit SHA is given in the handoff. Worktree must be clean at handoff.

