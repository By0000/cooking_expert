# CookingSystem Progress

Updated 2026-12-25. Shared registry now uses transactional writes, SQLite busy timeout, atomic fsynced JSON publication, expected revision checks and rollback cleanup. Knowledge-base mutation routes in both backends delegate to the shared service. Device edits validate structured Midea/OpenFire contracts; BTBU calls are validated and never executed. Management build and unit tests pass; isolated migration passes. Neo4j live and browser E2E remain environment-blocked. Production data was not switched.
