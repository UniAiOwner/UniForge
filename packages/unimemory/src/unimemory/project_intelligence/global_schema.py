"""SQLite schema DDL for UPIS Phase 6.3 Global Intelligence Layer."""

from __future__ import annotations

import secrets
import sqlite3
from datetime import UTC, datetime


def init_global_schema(conn: sqlite3.Connection) -> None:
    if conn.row_factory is None:
        conn.row_factory = sqlite3.Row
    conn.execute("""
        CREATE TABLE IF NOT EXISTS global_layer_meta (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        );
    """)
    row = conn.execute("SELECT value FROM global_layer_meta WHERE key = 'digest_salt'").fetchone()
    if not row:
        conn.execute(
            "INSERT INTO global_layer_meta (key, value) VALUES ('digest_salt', ?)",
            (secrets.token_hex(32),),
        )

    conn.execute("""
        CREATE TABLE IF NOT EXISTS global_sharing_policies (
            project_id TEXT PRIMARY KEY,
            authorized INTEGER NOT NULL DEFAULT 0,
            authorized_by TEXT NOT NULL DEFAULT '',
            authorized_at TEXT NOT NULL DEFAULT '',
            withdrawn_at TEXT NOT NULL DEFAULT '',
            retention_policy TEXT NOT NULL DEFAULT 'REVOKE_UNPUBLISHED_AND_DECREMENT',
            contributor_digest TEXT NOT NULL DEFAULT '',
            governance_approval_request_id TEXT NOT NULL DEFAULT '',
            governance_operation_id TEXT NOT NULL DEFAULT '',
            credential_sha256 TEXT NOT NULL DEFAULT '',
            key_id TEXT NOT NULL DEFAULT ''
        );
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS global_intelligence_contributions (
            contribution_id TEXT PRIMARY KEY,
            contributor_digest TEXT NOT NULL,
            pattern_key TEXT NOT NULL,
            category TEXT NOT NULL,
            title TEXT NOT NULL,
            description TEXT NOT NULL,
            lifecycle_status TEXT NOT NULL CHECK(
                lifecycle_status IN (
                    'CANDIDATE','CLASSIFIED','SANITIZED','VALIDATED',
                    'APPROVED','AGGREGATED','INDEXED','REJECTED','WITHDRAWN'
                )
            ),
            sanitization_passed INTEGER NOT NULL DEFAULT 0,
            rejection_reasons_json TEXT NOT NULL DEFAULT '[]',
            approved_by TEXT NOT NULL DEFAULT '',
            approved_at TEXT NOT NULL DEFAULT '',
            audit_provenance_json TEXT NOT NULL DEFAULT '{}',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            governance_approval_request_id TEXT NOT NULL DEFAULT '',
            governance_operation_id TEXT NOT NULL DEFAULT '',
            credential_sha256 TEXT NOT NULL DEFAULT '',
            key_id TEXT NOT NULL DEFAULT '',
            UNIQUE(contributor_digest, pattern_key)
        );
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS global_architectural_patterns (
            pattern_key TEXT PRIMARY KEY,
            category TEXT NOT NULL,
            title TEXT NOT NULL,
            description TEXT NOT NULL,
            contributor_count INTEGER NOT NULL DEFAULT 0,
            min_required_contributors INTEGER NOT NULL DEFAULT 3,
            aggregation_revision INTEGER NOT NULL DEFAULT 1,
            status TEXT NOT NULL CHECK(status IN ('PENDING_THRESHOLD','APPROVED','INDEXED','WITHDRAWN')),
            updated_at TEXT NOT NULL
        );
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS global_aggregate_approvals (
            approval_reference TEXT PRIMARY KEY,
            aggregate_id TEXT NOT NULL,
            source_revision TEXT NOT NULL,
            decision TEXT NOT NULL CHECK(decision IN ('APPROVED','REVOKED')),
            actor_id TEXT NOT NULL,
            actor_type TEXT NOT NULL CHECK(actor_type IN ('human','governor','founder')),
            rationale TEXT NOT NULL DEFAULT '',
            approved_at TEXT NOT NULL,
            revoked_at TEXT NOT NULL DEFAULT '',
            governance_approval_request_id TEXT NOT NULL DEFAULT '',
            governance_operation_id TEXT NOT NULL DEFAULT '',
            credential_sha256 TEXT NOT NULL DEFAULT '',
            key_id TEXT NOT NULL DEFAULT ''
        );
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS global_aggregate_approval_events (
            event_id TEXT PRIMARY KEY,
            approval_reference TEXT NOT NULL,
            aggregate_id TEXT NOT NULL,
            event_type TEXT NOT NULL CHECK(event_type IN ('APPROVED','REVOKED')),
            actor_id TEXT NOT NULL,
            actor_type TEXT NOT NULL CHECK(actor_type IN ('human','governor','founder')),
            rationale TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            governance_approval_request_id TEXT NOT NULL DEFAULT '',
            credential_sha256 TEXT NOT NULL DEFAULT '',
            FOREIGN KEY(approval_reference) REFERENCES global_aggregate_approvals(approval_reference)
        );
    """)
    sharing_columns = {
        row["name"] for row in conn.execute("PRAGMA table_info(global_sharing_policies)").fetchall()
    }
    for column, column_type in (
        ("contributor_digest", "TEXT NOT NULL DEFAULT ''"),
        ("governance_approval_request_id", "TEXT NOT NULL DEFAULT ''"),
        ("governance_operation_id", "TEXT NOT NULL DEFAULT ''"),
        ("credential_sha256", "TEXT NOT NULL DEFAULT ''"),
        ("key_id", "TEXT NOT NULL DEFAULT ''"),
    ):
        if column not in sharing_columns:
            conn.execute(f"ALTER TABLE global_sharing_policies ADD COLUMN {column} {column_type}")

    contribution_columns = {
        row["name"] for row in conn.execute("PRAGMA table_info(global_intelligence_contributions)").fetchall()
    }
    for column, column_type in (
        ("governance_approval_request_id", "TEXT NOT NULL DEFAULT ''"),
        ("governance_operation_id", "TEXT NOT NULL DEFAULT ''"),
        ("credential_sha256", "TEXT NOT NULL DEFAULT ''"),
        ("key_id", "TEXT NOT NULL DEFAULT ''"),
    ):
        if column not in contribution_columns:
            conn.execute(f"ALTER TABLE global_intelligence_contributions ADD COLUMN {column} {column_type}")

    # Fail closed for historical actor-label-only source consent and contribution approvals.
    conn.execute(
        """
        UPDATE global_sharing_policies
        SET authorized = 0,
            withdrawn_at = CASE WHEN withdrawn_at = '' THEN 'LEGACY_UNVERIFIED' ELSE withdrawn_at END
        WHERE authorized = 1 AND (
            governance_approval_request_id = '' OR governance_operation_id = ''
            OR credential_sha256 = '' OR key_id = '' OR contributor_digest = ''
        )
        """
    )
    conn.execute(
        """
        UPDATE global_intelligence_contributions
        SET lifecycle_status = 'WITHDRAWN', updated_at = ?
        WHERE lifecycle_status IN ('APPROVED','AGGREGATED','INDEXED') AND (
            governance_approval_request_id = '' OR governance_operation_id = ''
            OR credential_sha256 = '' OR key_id = ''
        )
        """,
        (datetime.now(UTC).isoformat(),),
    )
    conn.execute(
        """
        UPDATE global_architectural_patterns
        SET status = 'WITHDRAWN', contributor_count = 0, updated_at = ?
        WHERE status IN ('APPROVED','INDEXED')
          AND pattern_key IN (
              SELECT pattern_key FROM global_intelligence_contributions
              WHERE lifecycle_status = 'WITHDRAWN'
                AND (
                    governance_approval_request_id = '' OR governance_operation_id = ''
                    OR credential_sha256 = '' OR key_id = ''
                )
          )
        """,
        (datetime.now(UTC).isoformat(),),
    )

    approval_columns = {
        row["name"] for row in conn.execute("PRAGMA table_info(global_aggregate_approvals)").fetchall()
    }
    for column, column_type in (
        ("governance_approval_request_id", "TEXT NOT NULL DEFAULT ''"),
        ("governance_operation_id", "TEXT NOT NULL DEFAULT ''"),
        ("credential_sha256", "TEXT NOT NULL DEFAULT ''"),
        ("key_id", "TEXT NOT NULL DEFAULT ''"),
    ):
        if column not in approval_columns:
            conn.execute(f"ALTER TABLE global_aggregate_approvals ADD COLUMN {column} {column_type}")
    event_columns = {
        row["name"] for row in conn.execute("PRAGMA table_info(global_aggregate_approval_events)").fetchall()
    }
    for column, column_type in (
        ("governance_approval_request_id", "TEXT NOT NULL DEFAULT ''"),
        ("credential_sha256", "TEXT NOT NULL DEFAULT ''"),
    ):
        if column not in event_columns:
            conn.execute(f"ALTER TABLE global_aggregate_approval_events ADD COLUMN {column} {column_type}")

    conn.execute("""
        CREATE TRIGGER IF NOT EXISTS prevent_aggregate_approval_event_update
        BEFORE UPDATE ON global_aggregate_approval_events
        BEGIN SELECT RAISE(ABORT, 'aggregate approval events are append-only'); END;
    """)
    conn.execute("""
        CREATE TRIGGER IF NOT EXISTS prevent_aggregate_approval_event_delete
        BEFORE DELETE ON global_aggregate_approval_events
        BEGIN SELECT RAISE(ABORT, 'aggregate approval events are append-only'); END;
    """)
    conn.commit()

