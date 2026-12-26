"""
UniBus SQLite WAL Database Persistence Layer.
"""

import logging
import sqlite3
from pathlib import Path
from contextlib import contextmanager
from typing import Generator
from unibus.config import CANONICAL_DB_PATH

logger = logging.getLogger(__name__)


SCHEMA_SQL = """
-- 1. Architectural Constraints Tuple Space
CREATE TABLE IF NOT EXISTS architectural_constraints (
    constraint_key TEXT PRIMARY KEY,
    domain TEXT NOT NULL DEFAULT 'GENERAL',
    value_json TEXT NOT NULL,
    unit TEXT,
    rationale TEXT,
    imposing_agent TEXT NOT NULL DEFAULT 'system',
    version INTEGER NOT NULL DEFAULT 1,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_constraints_domain ON architectural_constraints(domain);

-- 2. Architectural Decision Records (ADRs)
CREATE TABLE IF NOT EXISTS architectural_decisions (
    decision_id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'ACCEPTED',
    decision_text TEXT NOT NULL DEFAULT '',
    rationale TEXT NOT NULL DEFAULT '',
    consequences TEXT NOT NULL DEFAULT '',
    author_agent TEXT NOT NULL DEFAULT 'system',
    superseded_by TEXT,
    timestamp TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_decisions_status ON architectural_decisions(status);

-- 3. Work Item Leases (Atomic Mutex Locks)
CREATE TABLE IF NOT EXISTS work_leases (
    resource_id TEXT PRIMARY KEY,
    owner_agent TEXT NOT NULL,
    acquired_at TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    ttl_seconds INTEGER NOT NULL DEFAULT 60,
    scope TEXT NOT NULL DEFAULT 'global',
    metadata_json TEXT NOT NULL DEFAULT '{}'
);
CREATE INDEX IF NOT EXISTS idx_leases_expires ON work_leases(expires_at);

-- 4. Bus Priority Event Queue
CREATE TABLE IF NOT EXISTS bus_events (
    event_id TEXT PRIMARY KEY,
    topic TEXT NOT NULL,
    priority TEXT NOT NULL DEFAULT 'NORMAL',
    payload_json TEXT NOT NULL DEFAULT '{}',
    status TEXT NOT NULL DEFAULT 'PENDING',
    claimed_by TEXT,
    claimed_at TEXT,
    nack_count INTEGER NOT NULL DEFAULT 0,
    max_retries INTEGER NOT NULL DEFAULT 3,
    created_at TEXT NOT NULL,
    resolved_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_events_status_priority ON bus_events(status, priority, created_at);
CREATE INDEX IF NOT EXISTS idx_events_topic ON bus_events(topic);

-- 5. Agent Heartbeats & Telemetry
CREATE TABLE IF NOT EXISTS agent_heartbeats (
    agent_name TEXT PRIMARY KEY,
    status TEXT NOT NULL DEFAULT 'ACTIVE',
    current_task TEXT,
    last_seen TEXT NOT NULL,
    metadata_json TEXT NOT NULL DEFAULT '{}'
);

-- 6. Live Mesh Shared Blackboard (Pillar Intent & Working Context)
CREATE TABLE IF NOT EXISTS mesh_blackboard (
    entry_id TEXT PRIMARY KEY,
    mission_id TEXT NOT NULL,
    pillar TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'WORKING',
    intent_why TEXT NOT NULL,
    hypothesis TEXT NOT NULL DEFAULT '',
    affected_paths_json TEXT NOT NULL DEFAULT '[]',
    blocking_reason TEXT,
    trace_id TEXT,
    ttl_seconds INTEGER NOT NULL DEFAULT 300,
    expires_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_blackboard_mission ON mesh_blackboard(mission_id, pillar);
CREATE INDEX IF NOT EXISTS idx_blackboard_expires ON mesh_blackboard(expires_at);

-- 7. Mesh Idempotency Deduplication Ledger
CREATE TABLE IF NOT EXISTS mesh_dedup (
    idempotency_key TEXT PRIMARY KEY,
    trace_id TEXT NOT NULL,
    topic TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_mesh_dedup_trace ON mesh_dedup(trace_id);
"""


class DatabaseManager:
    """Manages SQLite WAL connection and transactions with fail-safe concurrency."""

    def __init__(self, db_path: Path = CANONICAL_DB_PATH):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.init_db()

    def get_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(
            str(self.db_path),
            timeout=10.0,
            isolation_level=None
        )
        conn.execute("PRAGMA busy_timeout = 5000;")
        conn.execute("PRAGMA synchronous = NORMAL;")
        conn.row_factory = sqlite3.Row
        return conn

    @contextmanager
    def transaction(self) -> Generator[sqlite3.Connection, None, None]:
        conn = self.get_connection()
        try:
            conn.execute("BEGIN IMMEDIATE;")
            yield conn
            conn.execute("COMMIT;")
        except Exception:
            if conn.in_transaction:
                try:
                    conn.execute("ROLLBACK;")
                except sqlite3.Error as rollback_exc:
                    logger.warning("SQLite rollback failed during exception cleanup: %s", rollback_exc)
            raise
        finally:
            conn.close()

    def init_db(self):
        conn = self.get_connection()
        try:
            conn.execute("PRAGMA journal_mode = WAL;")
            conn.executescript(SCHEMA_SQL)
            cols = {r[1] for r in conn.execute("PRAGMA table_info(work_leases)").fetchall()}
            if "scope" not in cols:
                conn.execute("ALTER TABLE work_leases ADD COLUMN scope TEXT NOT NULL DEFAULT 'global';")

            event_cols = {r[1] for r in conn.execute("PRAGMA table_info(bus_events)").fetchall()}
            if "claimed_at" not in event_cols:
                conn.execute("ALTER TABLE bus_events ADD COLUMN claimed_at TEXT;")
            if "nack_count" not in event_cols:
                conn.execute("ALTER TABLE bus_events ADD COLUMN nack_count INTEGER NOT NULL DEFAULT 0;")
            if "max_retries" not in event_cols:
                conn.execute("ALTER TABLE bus_events ADD COLUMN max_retries INTEGER NOT NULL DEFAULT 3;")
            conn.commit()
        finally:
            conn.close()
