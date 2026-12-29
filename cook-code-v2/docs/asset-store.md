# V2-4A asset store

`SQLiteAssetRepository` stores registry metadata in SQLite and JSON payloads under a sibling `assets/` directory. `AssetStore` is the application boundary: it persists successful Compiler results, links Recipe and Standard Process assets, and performs HIT/MISS/STALE checks without putting storage concerns into the Compiler.

```python
from cooking.infra.asset_store import AssetStore
from cooking.infra.registry import SQLiteAssetRepository

with SQLiteAssetRepository("var/registry.sqlite3", "var/assets") as registry:
    store = AssetStore(registry)
    decision = store.save_compile_result(compile_result, raw_content=input_data)
    # A later process can reopen the same paths and receive HIT.
    decision = store.check("dish_example")
    layers = store.get_layers("dish_example")  # raw, refined, canonical, process
```

Recipe and Standard Process reuse semantic fingerprints. Device and video rules remain in the shared registry contract and are not generated in V2-4A. The store does not connect to Neo4j or devices.
