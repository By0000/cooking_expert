# Shared Data Core

`cook-data-core` is an independent installable Python package at `cook-data-core/`. It has no import path into either application. The package contains:

- `DataPaths` and explicit `COOKING_DATA_ROOT` resolution;
- SQLite schema resources and `SQLiteAssetRepository`;
- content canonicalization and content/semantic hashes;
- asset/revision/provenance/reference models;
- JSON blob publication, graph projection registration and relation queries.

Both services install the same wheel. `cook-code-v2` keeps compatibility modules under `cooking.infra` so existing compiler, review and device code keeps its public imports. `cook-database/backend` imports only `cook_data_core` and never calls port 8003.

The package does not create a database when a configured root is missing. An explicit migration or initialization command is required. Production currently remains at `cook-code-v2/var/graph-demo`; the root `data/` switch is a separate maintenance operation.
