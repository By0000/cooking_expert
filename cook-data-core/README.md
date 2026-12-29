# cook-data-core

`cook-data-core` is the shared, installable persistence package for CookingSystem. It owns the SQLite registry schema, content-addressed JSON blob storage, revisions, provenance, graph projections and relation queries. It does not import either application and does not contain compiler, LLM or device execution logic.

```bat
cd /d D:\work\cookingsystem\cook-data-core
python -m pip install -e .
python -m pytest
```

Applications inject one explicit data root through `COOKING_DATA_ROOT` or `DataPaths.from_root(...)`. Missing registries fail instead of creating an accidental second business database.
