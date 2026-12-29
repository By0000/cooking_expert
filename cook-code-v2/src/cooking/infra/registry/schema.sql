PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS assets (
  asset_id TEXT PRIMARY KEY,
  asset_kind TEXT NOT NULL,
  natural_keys TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_assets_kind ON assets(asset_kind);
CREATE INDEX IF NOT EXISTS ix_assets_natural ON assets(json_extract(natural_keys, '$.dish_id'));

CREATE TABLE IF NOT EXISTS revisions (
  asset_id TEXT NOT NULL REFERENCES assets(asset_id),
  revision INTEGER NOT NULL,
  content_hash TEXT NOT NULL,
  semantic_fingerprint TEXT,
  gen_key TEXT NOT NULL,
  schema_name TEXT NOT NULL,
  schema_version TEXT NOT NULL,
  provenance TEXT NOT NULL,
  status TEXT NOT NULL,
  hit_eligible INTEGER NOT NULL DEFAULT 1,
  blob_path TEXT NOT NULL,
  bytes INTEGER NOT NULL,
  created_at TEXT NOT NULL,
  PRIMARY KEY (asset_id, revision)
);
CREATE INDEX IF NOT EXISTS ix_rev_content ON revisions(content_hash);
CREATE INDEX IF NOT EXISTS ix_rev_semantic ON revisions(semantic_fingerprint);
CREATE INDEX IF NOT EXISTS ix_rev_genkey ON revisions(gen_key);

CREATE TABLE IF NOT EXISTS generations (
  gen_key TEXT PRIMARY KEY,
  asset_id TEXT NOT NULL,
  revision INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS graph_projections (
  process_asset_id TEXT NOT NULL,
  process_revision INTEGER NOT NULL,
  graph_content_hash TEXT NOT NULL,
  graph_schema_version TEXT NOT NULL,
  gen_key TEXT NOT NULL,
  blob_path TEXT NOT NULL,
  bytes INTEGER NOT NULL,
  projection_generator_id TEXT NOT NULL,
  projection_generator_version TEXT NOT NULL,
  neo4j_import_status TEXT NOT NULL DEFAULT 'pending',
  neo4j_imported_at TEXT,
  created_at TEXT NOT NULL,
  PRIMARY KEY (process_asset_id, process_revision, graph_content_hash),
  FOREIGN KEY (process_asset_id, process_revision) REFERENCES revisions(asset_id, revision)
);
CREATE INDEX IF NOT EXISTS ix_proj_genkey ON graph_projections(gen_key);

CREATE TABLE IF NOT EXISTS edges (
  src_asset_id TEXT NOT NULL,
  src_revision INTEGER NOT NULL,
  dst_asset_id TEXT NOT NULL,
  dst_revision INTEGER NOT NULL,
  edge_kind TEXT NOT NULL CHECK (edge_kind IN ('recipe_to_process', 'process_to_artifact', 'device_to_artifact', 'video_to_recipe', 'recipe_to_graph')),
  created_at TEXT NOT NULL,
  PRIMARY KEY (src_asset_id, src_revision, dst_asset_id, dst_revision, edge_kind)
);
CREATE INDEX IF NOT EXISTS ix_edges_dst ON edges(dst_asset_id, dst_revision);

CREATE TABLE IF NOT EXISTS video_recipe_link (
  video_asset_id TEXT NOT NULL,
  recipe_asset_id TEXT NOT NULL,
  status TEXT NOT NULL CHECK (status IN ('unlinked', 'pending', 'linked')),
  created_at TEXT NOT NULL,
  PRIMARY KEY (video_asset_id, recipe_asset_id)
);

CREATE TABLE IF NOT EXISTS generation_attempts (
  gen_key TEXT NOT NULL,
  stage TEXT NOT NULL,
  ok INTEGER NOT NULL,
  error TEXT,
  attempted_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS recipe_metadata (
  recipe_id TEXT PRIMARY KEY,
  category TEXT NOT NULL DEFAULT '',
  tags_json TEXT NOT NULL DEFAULT '[]',
  deleted_at TEXT,
  deleted_reason TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_recipe_metadata_deleted ON recipe_metadata(deleted_at);

CREATE TABLE IF NOT EXISTS reviews (
  review_id TEXT PRIMARY KEY,
  recipe_id TEXT NOT NULL,
  target_recipe_id TEXT,
  name TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL CHECK (status IN ('pending_review','resolved','completed','rejected','resume_failed')),
  input_type TEXT NOT NULL DEFAULT '',
  source_name TEXT NOT NULL DEFAULT '',
  edit_layer TEXT NOT NULL DEFAULT '',
  raw_content_json TEXT,
  refined_json TEXT NOT NULL,
  structured_json TEXT NOT NULL,
  issues_json TEXT NOT NULL DEFAULT '[]',
  provenance_json TEXT NOT NULL,
  resolution_note TEXT NOT NULL DEFAULT '',
  last_error TEXT NOT NULL DEFAULT '',
  result_recipe_revision INTEGER,
  result_process_revision INTEGER,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_reviews_status ON reviews(status, updated_at);
CREATE INDEX IF NOT EXISTS ix_reviews_recipe ON reviews(recipe_id, status);

CREATE TABLE IF NOT EXISTS review_events (
  event_id INTEGER PRIMARY KEY AUTOINCREMENT,
  review_id TEXT NOT NULL REFERENCES reviews(review_id),
  at TEXT NOT NULL,
  actor TEXT NOT NULL DEFAULT 'local',
  action TEXT NOT NULL CHECK (action IN ('created','edit_saved','approved','rejected','resume_validation_failed','completed','resume_failed')),
  note TEXT NOT NULL DEFAULT '',
  snapshot_json TEXT,
  detail_json TEXT
);
CREATE INDEX IF NOT EXISTS ix_review_events_review ON review_events(review_id, event_id);

CREATE TABLE IF NOT EXISTS refined_recipes (
  refined_id INTEGER PRIMARY KEY AUTOINCREMENT,
  recipe_id TEXT NOT NULL,
  revision INTEGER NOT NULL,
  refined_json TEXT NOT NULL,
  source_hash TEXT NOT NULL DEFAULT '',
  provenance_json TEXT,
  created_at TEXT NOT NULL,
  UNIQUE(recipe_id, revision)
);
CREATE INDEX IF NOT EXISTS ix_refined_recipes_recipe ON refined_recipes(recipe_id, revision);

CREATE TABLE IF NOT EXISTS execution_tasks (
 task_id TEXT PRIMARY KEY, recipe_id TEXT NOT NULL, device_id TEXT NOT NULL,
 process_asset_id TEXT, process_revision INTEGER, artifact_asset_id TEXT, artifact_revision INTEGER,
 requires_review INTEGER NOT NULL DEFAULT 0, warnings_acknowledged INTEGER NOT NULL DEFAULT 0,
 status TEXT NOT NULL CHECK(status IN ('prepared','waiting_device','cancelled')),
 created_at TEXT NOT NULL, updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS execution_task_events (
 event_id INTEGER PRIMARY KEY AUTOINCREMENT, task_id TEXT NOT NULL REFERENCES execution_tasks(task_id),
 event_type TEXT NOT NULL CHECK(event_type IN ('created','artifact_loaded','artifact_generated','warnings_acknowledged','waiting_device_declared','cancelled')),
 payload_json TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_task_events ON execution_task_events(task_id,event_id);
CREATE TRIGGER IF NOT EXISTS task_events_no_update BEFORE UPDATE ON execution_task_events
BEGIN SELECT RAISE(ABORT,'execution_task_events is append-only'); END;
CREATE TRIGGER IF NOT EXISTS task_events_no_delete BEFORE DELETE ON execution_task_events
BEGIN SELECT RAISE(ABORT,'execution_task_events is append-only'); END;

CREATE TABLE IF NOT EXISTS recipe_identity_tags (
  recipe_id TEXT PRIMARY KEY,
  code TEXT NOT NULL UNIQUE CHECK(length(code)=3 AND code NOT GLOB '*[^0-9]*' AND CAST(code AS INTEGER) BETWEEN 54 AND 999),
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS kb_archive (
  layer TEXT NOT NULL,
  asset_id TEXT NOT NULL,
  revision INTEGER NOT NULL,
  deleted_at TEXT NOT NULL,
  actor TEXT NOT NULL DEFAULT 'local',
  reason TEXT NOT NULL DEFAULT '',
  PRIMARY KEY (layer, asset_id, revision)
);
CREATE INDEX IF NOT EXISTS ix_kb_archive_asset ON kb_archive(asset_id, revision);

CREATE TABLE IF NOT EXISTS kb_events (
  event_id INTEGER PRIMARY KEY AUTOINCREMENT,
  layer TEXT NOT NULL,
  asset_id TEXT NOT NULL,
  revision INTEGER NOT NULL,
  action TEXT NOT NULL,
  actor TEXT NOT NULL DEFAULT 'local',
  reason TEXT NOT NULL DEFAULT '',
  before_revision INTEGER,
  after_revision INTEGER,
  detail_json TEXT NOT NULL DEFAULT '{}',
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_kb_events_asset ON kb_events(layer, asset_id, revision, event_id);
