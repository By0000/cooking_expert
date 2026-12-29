# V2 Core SSE Contract

Contract identifier: `v2-core-sse/1`.

This is a versioned V2 Compiler transport contract. It is **not** the legacy 5001 wire contract.

| Event | V2 Core v1 payload |
|---|---|
| `start` | `contract`, `job_id`, `recipe_id`, `stages` |
| `progress` | `contract`, `stage`, `progress`, `message` |
| `complete` | `contract`, `final_json` |
| `review_required` | `contract`, `status=pending_review`, `stage`, `review` |
| `error` | `contract`, `message`, `code`, `stage` |

Terminal states are distinct: `complete` means compilation succeeded, `review_required` means a human decision is required and is not a system failure, and `error` means compilation or execution failed.

## Legacy 5001 comparison

The legacy 5001 stream emits `start` with `total_steps` and `recipe_name`; `progress` includes `stage` plus legacy phase-specific fields; `complete` contains the legacy processing result; and `error` contains `message`. The current V2 Compiler does not produce the legacy fine-grained execution plan, so it must not synthesize `total_steps` or claim its `final_json` is the old complete processing result.

The existing `CulinaryMaster/src/services/internalApiClient.ts` consumer reads those legacy start fields, forwards progress as `RefinementProgress`, maps legacy `complete` into a `{name, ingredients, steps}` recipe, and throws on `error`. It has no `review_required` branch. It is therefore not compatible with this V2 Core contract. A future consumer migration must version/negotiate this contract, handle `review_required` explicitly, read V2 progress fields, and map `final_json` deliberately. Retiring the legacy 5001 consumer needs a separate integration gate.
