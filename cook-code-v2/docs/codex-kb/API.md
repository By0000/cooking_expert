# Knowledge Base API (round 2)

The FastAPI application exposes these management routes. Record keys are opaque URL safe values generated from layer, asset ID and revision.

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/kb/records?layer=raw\|refined\|process\|device&q=&recipe_id=&device_id=&state=current\|archived\|all&page=&page_size=` | Filtered, paginated records |
| GET | `/api/kb/records/{key}` | Payload, sources, editable fields and history |
| GET | `/api/kb/records/{key}/impact` | Edges, active task references and archive decision |
| PATCH | `/api/kb/records/{key}` | Append a validated manual process/device revision; requires `base_revision`, `selector`, `changes` |
| DELETE | `/api/kb/records/{key}?base_revision=N&reason=` | Archive an existing refined/process/device revision |
| POST | `/api/kb/records/{key}/restore` | Remove the archive marker without promoting an old revision |
| GET | `/api/kb/graphs/{recipe_id}` | Read existing legacy/V2 graph registration and Neo4j verification state |

Raw recipe creation and raw/refined asynchronous edits continue to use the existing `/api/recipes` endpoints. The KB routes do not create execution tasks or dispatch devices.

## Recipe maintenance routes

| Method | Path | Notes |
|---|---|---|
| POST | `/api/recipes` | Raw recipe create; accepts `text`, `markdown`, or `structured_json`; existing service enforces size and duplicate rules. |
| GET | `/api/recipes/{recipe_id}` | Raw/refined/canonical/process detail and editability flags. |
| POST | `/api/recipes/{recipe_id}/raw` | Raw edit; returns `202` and uses the existing job/event stream. |
| POST | `/api/recipes/{recipe_id}/refined` | Refined edit; source/provenance checks happen before task submission. |
| POST | `/api/recipes/{recipe_id}/soft-delete` | Whole-recipe recoverable delete; associated layers remain physically stored. |
| POST | `/api/recipes/{recipe_id}/restore` | Restore whole recipe visibility. |

## Graph response and editing

`GET /api/kb/records/{key}` returns `graph` for `process` and `device` records. The standard graph contains nodes from `root_function` and `children`, plus `contains` and `depends_on` edges. Device graphs contain sequential nodes from BTBU机械臂 `payload.execution.calls` or 美的微蒸烤一体机 `payload.cooking_workflow`; comments and unsupported calls are read-only. The UI renders this response as SVG with node selection and an attribute editor.

Standard edit requests use `selector.function_id`; BTBU机械臂 uses `selector.index` and a validated string `changes.value`; 美的微蒸烤一体机 uses the same index and an object containing only `instruction`. Responses include the new revision and new key, and clients reload using that key.
