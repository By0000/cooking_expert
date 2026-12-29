# V2-6 recipe graph

SQLite/file assets remain the source of truth. The pure `GraphProjector` reads persisted Canonical JSON and optionally Standard Process V1.2. `cooking.graph.service` saves the projection and its source asset IDs/revisions/hashes in the existing `graph_projections` table plus a JSON blob. It does not modify either IR payload.

Recipe, Hyperedge (one per concrete step), and state occurrences are recipe-owned. Ingredient, Action, Tool, state definitions and StandardFunction definitions are shared. Ingredient amounts live on recipe relationships; input/output states are scoped by recipe, abstract, step and role. Dependencies preserve `dependent -> prerequisite` within an abstract; self-loops, cycles and invalid endpoints are rejected. Step prose is not copied; actions, times and structured parameters are projected. Tools are projected only when explicitly declared in Standard Process `params.tools`; Canonical V1.0 has no tool field, so a recipe with no tool declarations returns no tool associations.

## Offline demo and query

Run from the repository root:

```powershell
$env:PYTHONPATH = 'src'
$env:PYTHONIOENCODING = 'utf-8'
python scripts/demo_graph.py 'tests/golden/baseline/standard_process/dish_冬笋炒肉丝/source_graph.json' --root var/graph-demo --output docs/examples/v2-6/recipe_projection.json
python -m apps.ops.main graph --registry var/graph-demo/registry.sqlite3 query 'dish_冬笋炒肉丝'
python -m apps.ops.main graph --registry var/graph-demo/registry.sqlite3 find Ingredient '冬笋'
python -m apps.ops.main graph --registry var/graph-demo/registry.sqlite3 find Action '腌制'
python -m apps.ops.main graph --registry var/graph-demo/registry.sqlite3 find Tool '蒸锅'
```

`query` includes steps (`Hyperedge` nodes), INPUT/OUTPUT states, DEPENDS_ON edges and IMPLEMENTS links to StandardFunction definitions. Use `find StandardFunction <definition-key>` to find recipes using a definition. A query reports stale source references, and current-source projections are rebuilt explicitly with `graph project <Recipe ID>`.

The demo imports a real frozen Compiler artifact as Canonical, persists it and the generated Standard Process through AssetStore, projects twice, closes/reopens the store, and queries ingredients. It makes no LLM or database network calls.

## Neo4j synchronization

The optional driver dependency is `pip install '.[graph]'` (Neo4j Python driver 5.x). Configure the existing `config/graph.toml` URI, username and database, and `graph.password` in the new project's secrets file (`COOKING_SECRETS_FILE` is supported). No old configuration or credentials are used.

```powershell
python -m apps.ops.main graph --registry var/graph-demo/registry.sqlite3 project 'dish_冬笋炒肉丝' --sync
```

`Neo4jGraphStore.query_recipe(recipe_id)` and `find_recipes('Ingredient'|'Action'|'Tool'|'StandardFunction', value)` provide direct database queries. The CLI `query/find` commands read persisted projections and work offline. Nodes have explicit labels and unique `(kind, key)` identities in namespace `V26Entity`; typed roles are stored on `V26_REL.type` with recipe ownership on each relationship.

Updates atomically replace one recipe's owned instances and relationships. Shared definitions are retained, including unreferenced definitions. The recipe node is locked during replacement. A failed transaction rolls back the graph; SQLite retains the JSON projection and `failed` sync status. Repeating the same command retries; `pending/imported/failed` are stored outside the payload. A disabled/unconfigured sink retains `pending` and does not claim a successful import. Canonical-only projections use the Recipe revision as the registry anchor until a Standard Process exists; with Standard Process present they use its revision.

Deleting a derived graph never deletes primary assets. A durable deletion intent can be queued offline; add `--sync` to apply it to Neo4j. No database-wide deletion is exposed:

```powershell
python -m apps.ops.main graph --registry var/graph-demo/registry.sqlite3 delete 'dish_冬笋炒肉丝' --confirm-recipe-id 'dish_冬笋炒肉丝' --sync
```

Re-run `project ... --sync` to rebuild from the primary store. The current environment has an empty Neo4j URI: actual Neo4j writes, queries and deletes are **NOT VERIFIED**. Offline tests cover deterministic projections, transaction orchestration with a recording driver, recipe ownership, update/delete isolation and failure/retry persistence; they do not execute Cypher in a database.
