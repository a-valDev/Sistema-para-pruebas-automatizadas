"""SQLite persistence. Connections belong to the calling thread."""
import json
import sqlite3
import uuid
from threading import RLock
from contextlib import contextmanager
from datetime import datetime, timezone

from . import config

def uid():
    return uuid.uuid4().hex

def now():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")

def encode(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))

def decode(value):
    return json.loads(value)

_db_lock = RLock()

@contextmanager
def connection():
    with _db_lock:
        with _connection() as conn:
            yield conn

@contextmanager
def _connection():
    conn = sqlite3.connect(config.DB, timeout=15, uri=True)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA busy_timeout=15000")
    try:
        yield conn
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
    finally:
        conn.close()

_anchor = None

def initialize():
    global _anchor
    _anchor = sqlite3.connect(config.DB, uri=True, check_same_thread=False)
    with connection() as conn:
        conn.execute("PRAGMA journal_mode=MEMORY")
        conn.execute("CREATE TABLE IF NOT EXISTS schema_migrations (name TEXT PRIMARY KEY)")
        for script in sorted(config.MIGRATIONS.glob("*.sql")):
            if not conn.execute("SELECT 1 FROM schema_migrations WHERE name=?", (script.name,)).fetchone():
                # Migration files are bundled with this program, not imported from projects.
                conn.executescript(script.read_text(encoding="utf-8"))
                conn.execute("INSERT INTO schema_migrations(name) VALUES (?)", (script.name,))
        # A previous process may have stopped during execution.
        conn.execute("UPDATE runs SET state='cancelled', ended_at=? WHERE state IN ('running','queued')", (now(),))
        conn.execute("UPDATE results SET state='cancelled', summary='El proceso anterior se interrumpió.' WHERE state IN ('running','queued')")

def close():
    global _anchor
    if _anchor is not None:
        _anchor.close()
        _anchor = None

def query(sql, args=()):
    with connection() as conn:
        return [dict(row) for row in conn.execute(sql, args)]

def one(sql, args=()):
    rows = query(sql, args)
    return rows[0] if rows else None

def write(sql, args=()):
    with connection() as conn:
        conn.execute(sql, args)

def project(pid):
    row = one("SELECT * FROM projects WHERE id=?", (pid,))
    if row:
        row["stack"] = decode(row["stack"])
    return row

def projects():
    rows = query("SELECT p.*, (SELECT COUNT(*) FROM runs r WHERE r.project_id=p.id) AS run_count FROM projects p ORDER BY created_at DESC")
    for row in rows:
        row["stack"] = decode(row["stack"])
    return rows

def automations(pid):
    rows = query("SELECT * FROM automations WHERE project_id=? ORDER BY created_at", (pid,))
    for row in rows:
        row["config"] = decode(row["config"])
    return rows

def run(rid):
    row = one("SELECT * FROM runs WHERE id=?", (rid,))
    if row is None:
        return None
    row["plan"] = decode(row["plan"])
    row["results"] = query("SELECT * FROM results WHERE run_id=? ORDER BY position", (rid,))
    for result in row["results"]:
        result["details"] = decode(result["details"])
    row["counts"] = {}
    for result in row["results"]:
        state = result["state"]
        row["counts"][state] = row["counts"].get(state, 0) + 1
    return row

def runs():
    return query("""SELECT r.id,r.project_id,r.project_name,r.state,r.created_at,r.started_at,r.ended_at,
      COUNT(s.id) AS total, SUM(CASE WHEN s.state='passed' THEN 1 ELSE 0 END) AS passed,
      SUM(CASE WHEN s.state='failed' THEN 1 ELSE 0 END) AS failed,
      SUM(CASE WHEN s.state='error' THEN 1 ELSE 0 END) AS errors,
      SUM(CASE WHEN s.state='skipped' THEN 1 ELSE 0 END) AS skipped
      FROM runs r LEFT JOIN results s ON s.run_id=r.id GROUP BY r.id ORDER BY r.created_at DESC LIMIT 200""")
