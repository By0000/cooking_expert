# API

Expert backend runs on 8003 and management backend on 8004. Both expose recipe, revision, archive, history and graph read routes under `/api`. Management writes use `PATCH /api/kb/records/{key}` with `base_revision`; conflicts return 409. `GET /api/health` reports the configured data root.
