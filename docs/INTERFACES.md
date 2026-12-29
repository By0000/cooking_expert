# 双后端接口

## Expert API (`127.0.0.1:8003`)

The existing expert API remains compatible. Its routes include `/api/recipes`, `/api/jobs`, `/api/recipes/{id}/raw`, `/api/recipes/{id}/refined`, `/api/recipes/{id}/soft-delete`, `/api/recipes/{id}/restore`, `/api/recipes/{id}/assets`, `/api/kb/records`, `/api/kb/records/{key}`, `/api/kb/records/{key}/impact`, `/api/kb/records/{key}/restore`, and graph routes. It uses `cook_data_core` through the compatibility modules and preserves the existing compiler and device services.

## Management API (`127.0.0.1:8004`)

`cook-database/backend/main.py` provides an independent FastAPI service over the same injected data root:

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/health` | service and shared registry identity |
| GET | `/api/kb/records` | raw/refined/process/device lists with search and pagination |
| GET | `/api/kb/records/{key}` | payload, graph, sources and revision history |
| GET | `/api/kb/records/{key}/impact` | relation references and archive decision data |
| PATCH | `/api/kb/records/{key}` | validated process/device revision append |
| DELETE | `/api/kb/records/{key}` | layer archive marker |
| POST | `/api/kb/records/{key}/restore` | remove archive marker |
| GET | `/api/kb/graphs/{recipe_id}` | local projection registration and Neo4j configuration state |
| GET | `/api/recipes` / `/api/recipes/{id}` | recipe listing and detail |
| POST | `/api/jobs` | raw/refined management save job |
| GET | `/api/jobs/{job_id}` | job result polling |
| POST | `/api/recipes/{id}/raw` | raw revision save |
| POST | `/api/recipes/{id}/refined` | refined revision save |
| POST | `/api/recipes/{id}/soft-delete` | whole recipe soft delete |
| POST | `/api/recipes/{id}/restore` | whole recipe restore |

The management Vite server at `127.0.0.1:5174` proxies `/api` only to 8004. It never falls back to 8003.

## Known limitations

The independent management service currently implements direct raw/refined persistence and the existing process graph/editor contract. Full compiler-driven refinement, complete device adapter validation, Neo4j content querying, exhaustive archive history and production-grade audit policy remain follow-up work; no simulated business values are returned for those missing capabilities.
