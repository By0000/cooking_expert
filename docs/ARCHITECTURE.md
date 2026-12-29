# Architecture

Two independent FastAPI services share one SQLite registry and immutable JSON asset root through `cook-data-core`. Expert-only compiler, LLM and device translation remain in cook-code-v2. Management UI talks only to 8004. Graph browsing is read-only and distinguishes legacy files, local projections and optional Neo4j.
