# Golden generation and use notes

Date: 2026-12-07

The 53 frozen structured artifacts under `tests/golden/baseline/compiler/` are historical structured/final artifacts. Their approved use is schema compatibility, Canonical IR lifting, field preservation, and exact roundtrip checks. They do not prove that the current Compiler can reproduce the artifacts from raw inputs.

Non-destructive analysis is recorded in `tests/replay/golden_analysis.json`:

- 53 frozen artifacts inspected;
- 46 files have phase names or descriptions that differ from current code constants;
- 19 historical `depends_on` self-loops are present;
- 8 same-dish intermediate/output pairs have different hashes and are recorded as generation mismatches.

The phase mismatch means “inconsistent with the current code generation,” not a claimed precise age or timestamp. The self-loops are retained as historical evidence and are not edited. Downstream `data/output`, graph, Standard Process, and device-mapped files must not be treated as pure Compiler output or assumed to share the generation of a same-dish `04_structured.json`.

New-versus-old Compiler equivalence must be established by the dedicated replay framework using the same raw/stage input and fixed response semantics. GM-01 roundtrip success cannot substitute for that differential replay.
