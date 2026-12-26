"""
UniMemory Tier 1: Working Context Memory
========================================
Turn-by-turn context paging and active working cache.
"""

import json
import sqlite3
from datetime import UTC, datetime, timedelta
from typing import Any

from unimemory.config import MAX_WORKING_ITEMS, WORKING_MEMORY_TTL_HOURS
from unimemory.db import (
    db_transaction,
    delete_fts_entry,
    get_db_connection,
    upsert_fts_entry,
)
from unimemory.exceptions import WorkingMemoryCapacityError
from unimemory.models import WorkingMemoryClass, WorkingMemoryItem


class WorkingMemoryManager:

    def __init__(self, db_conn: sqlite3.Connection | None = None):
        self._conn = db_conn

    def _get_conn(self) -> sqlite3.Connection:
        if self._conn is not None:
            return self._conn
        return get_db_connection()

    def set(
        self,
        key: str,
        value: Any,
        project_scope: str = "GLOBAL",
        priority: int = 1,
        ttl_hours: int = WORKING_MEMORY_TTL_HOURS,
        memory_class: str = "SESSION",
        max_items_per_scope: int = MAX_WORKING_ITEMS,
    ) -> WorkingMemoryItem:
        """
        Stores or updates a working context item scoped by composite (project_scope, key)
        with memory class validation and bounded capacity eviction.
        """
        mem_class = WorkingMemoryClass(memory_class.strip().upper()).value
        conn = self._get_conn()
        val_json = json.dumps(value) if not isinstance(value, str) else value
        now = datetime.now(UTC)
        expires = None if mem_class == "PINNED" else (now + timedelta(hours=ttl_hours)).isoformat()
        now_str = now.isoformat()
        fts_doc_id = f"{project_scope}:{key}"

        with db_transaction(conn):
            conn.execute(
                """
                INSERT INTO working_context (key, value_json, project_scope, priority, memory_class, created_at, expires_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(project_scope, key) DO UPDATE SET
                    value_json = excluded.value_json,
                    priority = excluded.priority,
                    memory_class = excluded.memory_class,
                    created_at = excluded.created_at,
                    expires_at = excluded.expires_at;
                """,
                (key, val_json, project_scope, priority, mem_class, now_str, expires),
            )

            upsert_fts_entry(
                conn,
                doc_id=fts_doc_id,
                tier_name="working",
                entity_key=key,
                content_text=f"{key}: {val_json}",
                project=project_scope,
            )

            # Bounded capacity eviction (never evict PINNED items)
            count_row = conn.execute(
                "SELECT COUNT(*) FROM working_context WHERE project_scope = ?",
                (project_scope,),
            ).fetchone()
            total_in_scope = int(count_row[0]) if count_row else 0
            if total_in_scope > max_items_per_scope:
                overflow = total_in_scope - max_items_per_scope
                evict_rows = conn.execute(
                    """
                    SELECT key FROM working_context
                    WHERE project_scope = ? AND memory_class != 'PINNED'
                    ORDER BY priority ASC, created_at ASC, key ASC
                    LIMIT ?
                    """,
                    (project_scope, overflow),
                ).fetchall()
                for er in evict_rows:
                    ek = str(er["key"])
                    conn.execute(
                        "DELETE FROM working_context WHERE project_scope = ? AND key = ?",
                        (project_scope, ek),
                    )
                    delete_fts_entry(conn, doc_id=f"{project_scope}:{ek}", tier_name="working")

                remaining_row = conn.execute(
                    "SELECT COUNT(*) FROM working_context WHERE project_scope = ?",
                    (project_scope,),
                ).fetchone()
                if remaining_row and int(remaining_row[0]) > max_items_per_scope:
                    raise WorkingMemoryCapacityError(
                        f"Working memory scope '{project_scope}' exceeded capacity {max_items_per_scope} with non-evictable PINNED items."
                    )

        return WorkingMemoryItem(
            key=key,
            value_json=val_json,
            project_scope=project_scope,
            priority=priority,
            memory_class=mem_class,
            created_at=now_str,
            expires_at=expires,
        )

    def get(self, key: str, project_scope: str | None = None) -> WorkingMemoryItem | None:
        """Retrieves a single working context item (scoped if provided) if not expired."""
        conn = self._get_conn()
        now_str = datetime.now(UTC).isoformat()
        if project_scope is not None:
            row = conn.execute(
                """
                SELECT key, value_json, project_scope, priority, memory_class, created_at, expires_at
                FROM working_context
                WHERE project_scope = ? AND key = ? AND (expires_at IS NULL OR expires_at > ?)
                """,
                (project_scope, key, now_str),
            ).fetchone()
        else:
            row = conn.execute(
                """
                SELECT key, value_json, project_scope, priority, memory_class, created_at, expires_at
                FROM working_context
                WHERE key = ? AND (expires_at IS NULL OR expires_at > ?)
                ORDER BY priority DESC, created_at DESC
                LIMIT 1
                """,
                (key, now_str),
            ).fetchone()

        if not row:
            return None

        return WorkingMemoryItem(
            key=row["key"],
            value_json=row["value_json"],
            project_scope=row["project_scope"],
            priority=row["priority"],
            memory_class=row["memory_class"],
            created_at=str(row["created_at"]),
            expires_at=str(row["expires_at"]) if row["expires_at"] else None,
        )

    def list_active(self, project_scope: str | None = None, limit: int = MAX_WORKING_ITEMS) -> list[WorkingMemoryItem]:
        """Lists active unexpired working context items (auto-pruning expired entries)."""
        self.prune_expired()
        conn = self._get_conn()
        cur = conn.cursor()
        now_str = datetime.now(UTC).isoformat()

        if project_scope and project_scope != "GLOBAL":
            cur.execute("""
                SELECT key, value_json, project_scope, priority, created_at, expires_at
                FROM working_context
                WHERE (project_scope = ? OR project_scope = 'GLOBAL')
                  AND (expires_at IS NULL OR expires_at > ?)
                ORDER BY priority DESC, created_at DESC
                LIMIT ?
            """, (project_scope, now_str, limit))
        else:
            cur.execute("""
                SELECT key, value_json, project_scope, priority, created_at, expires_at
                FROM working_context
                WHERE (expires_at IS NULL OR expires_at > ?)
                ORDER BY priority DESC, created_at DESC
                LIMIT ?
            """, (now_str, limit))

        rows = cur.fetchall()
        return [
            WorkingMemoryItem(
                key=r["key"],
                value_json=r["value_json"],
                project_scope=r["project_scope"],
                priority=r["priority"],
                created_at=str(r["created_at"]),
                expires_at=str(r["expires_at"]) if r["expires_at"] else None
            )
            for r in rows
        ]

    def prune_expired(self) -> int:
        """Removes expired working context records and cleans FTS5 index."""
        conn = self._get_conn()
        cur = conn.cursor()
        now_str = datetime.now(UTC).isoformat()

        cur.execute("SELECT key, project_scope FROM working_context WHERE expires_at IS NOT NULL AND expires_at <= ?", (now_str,))
        expired_rows = cur.fetchall()

        if not expired_rows:
            return 0

        cur.execute("DELETE FROM working_context WHERE expires_at IS NOT NULL AND expires_at <= ?", (now_str,))
        for r in expired_rows:
            doc_id = f"{r['project_scope']}:{r['key']}"
            cur.execute("DELETE FROM memory_fts WHERE doc_id = ? AND tier_name = 'working'", (doc_id,))

        conn.commit()
        return len(expired_rows)
