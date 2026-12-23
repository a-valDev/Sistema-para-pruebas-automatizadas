CREATE TABLE IF NOT EXISTS projects (
 id TEXT PRIMARY KEY, name TEXT NOT NULL, source TEXT NOT NULL,
 root TEXT NOT NULL, stack TEXT NOT NULL, base_url TEXT NOT NULL DEFAULT '',
 created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS automations (
 id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
 name TEXT NOT NULL, kind TEXT NOT NULL, config TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS runs (
 id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id),
 project_name TEXT NOT NULL, state TEXT NOT NULL, created_at TEXT NOT NULL,
 started_at TEXT, ended_at TEXT, plan TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS results (
 id TEXT PRIMARY KEY, run_id TEXT NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
 task_id TEXT NOT NULL, name TEXT NOT NULL, kind TEXT NOT NULL,
 state TEXT NOT NULL, duration_ms INTEGER NOT NULL DEFAULT 0,
 summary TEXT NOT NULL DEFAULT '', details TEXT NOT NULL DEFAULT '[]',
 log TEXT NOT NULL DEFAULT '', position INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_runs_project ON runs(project_id, created_at DESC);
CREATE INDEX IF NOT EXISTS ix_results_run ON results(run_id, position);
