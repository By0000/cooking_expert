# Runtime configuration status

`config/app.toml` is an external runtime file resolved under `COOKING_PROJECT_ROOT` (or the process working directory when unset). It is separate from the read-only prompt resources bundled inside `cooking.compiler`.

Active limits:

- `limits.max_concurrency=2` is read by the V2 Core SSE worker gate; it prevents unbounded compilation threads.
- `limits.http_request_timeout_seconds=60` is read when the Gateway constructs a real HTTP provider. It is an HTTP request timeout, not a compilation deadline.
- `limits.max_llm_retry=2` is read by full and refined-resume compiler entry points and passed to JSON task retry handlers.

Not connected in this phase:

- `future_limits.stage_timeout_seconds=120` and `future_limits.recipe_timeout_seconds=600` record the approved target values for a future application orchestration layer. Synchronous Compiler calls do not currently enforce either deadline. They are intentionally outside active `limits` so configuration does not imply behavior that is not implemented.

Provider routing, model, base URL, and secrets are read through `config/llm.toml` plus the explicitly selected secrets file. `.env.example` only lists environment variables currently consumed by the code; it does not advertise unused direct LLM or Neo4j environment aliases. `secrets.toml.example` keeps every sensitive value blank.
