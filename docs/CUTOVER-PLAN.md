# Cutover Plan

Run `scripts/migrate_data.py` into an empty isolated target, compare SQLite checks, row counts and all asset hashes, then obtain explicit operator approval. Stop both writers, switch both services to the same `COOKING_DATA_ROOT`, verify read-only health, and retain the original database and backup for rollback. This phase does not switch production.
