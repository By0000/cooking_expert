# Standard Process V1.2

V2-4 connects successful Compiler finalization to a device-independent Standard Process function tree. With `features.process_build = true` in `config/app.toml`, `CompileResult.standard_process` and `CompileResult.process_metadata` are populated after Canonical Recipe IR is built.

The main process document retains the frozen V1.2 keys. Source identity, Canonical hash, node counts, Compiler provenance stages, and diagnostics live in the separate `*_standard.meta.json` sidecar.

Programmatic use:

```python
result = compile_recipe(raw_content=recipe, input_type="structured_json")
assert result.status == "ok"
process = result.standard_process
metadata = result.process_metadata
```

Build, validate, and inspect a legacy-compatible Compiler final JSON artifact:

```powershell
cooking-ops process build .\dish_graph.json .\out
# Optional, requires an explicitly configured Gateway provider and secret:
cooking-ops process build .\dish_graph.json .\out --use-llm
cooking-ops process validate .\out\dish_example_standard.json
cooking-ops process inspect .\out\dish_example_standard.json
```

Set `features.process_build = false` to stop automatic generation. `build_from_compile_result(..., enabled=False, legacy_fallback=...)` provides the explicit rollback hook for the existing mapper path; device adapters themselves remain V2-5 scope.

Canonical `depends_on` retains the dependent-to-prerequisite direction and is copied only within each abstract. Cross-abstract state relationships that the current Canonical contract cannot express remain Compiler diagnostics in the sidecar; the builder does not invent an edge. Self-loops, cycles, and cross-abstract Canonical edges are rejected.
