"""Priority Event Pub/Sub Mixin for UniBus."""

from __future__ import annotations

import json
import logging
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Iterator, List, Optional, Tuple

from unibus.config import MAX_EVENT_BYTES
from unibus.models import EventPriority, EventRecord, EventStatus, get_current_utc_iso, parse_utc_iso
from unibus.uds import publish_uds_sync

logger = logging.getLogger(__name__)

_SQL_BATCH_SIZE = 500


def _batched(items: List[str], batch_size: int = _SQL_BATCH_SIZE) -> Iterator[List[str]]:
    for idx in range(0, len(items), batch_size):
        yield items[idx : idx + batch_size]


def _topic_to_like_pattern(topic: str) -> str:
    escaped = topic.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return escaped.replace("*", "%")


class _BusEventsMixin:
    """Priority event publish, poll, claim, nack, and expiry operations."""

    def publish_event(
        self,
        topic: str,
        payload: Dict[str, Any],
        priority: EventPriority = EventPriority.NORMAL,
        event_id: Optional[str] = None,
        max_retries: int = 3,
    ) -> EventRecord:
        eid = event_id or f"evt_{uuid.uuid4().hex[:12]}"
        now_iso = get_current_utc_iso()
        max_retries = max(1, int(max_retries))
        payload_json = json.dumps(payload)
        payload_bytes = len(payload_json.encode("utf-8"))
        if payload_bytes > MAX_EVENT_BYTES:
            raise ValueError(
                f"Event payload size ({payload_bytes} bytes) exceeds MAX_EVENT_BYTES ({MAX_EVENT_BYTES})."
            )

        # 1. Persist to WAL DB
        with self.db.transaction() as conn:
            conn.execute(
                """
                INSERT INTO bus_events
                (event_id, topic, priority, payload_json, status, max_retries, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (eid, topic, priority.value, payload_json, EventStatus.PENDING.value, max_retries, now_iso)
            )

        event_rec = EventRecord(
            event_id=eid,
            topic=topic,
            priority=priority,
            payload_json=payload_json,
            status=EventStatus.PENDING,
            max_retries=max_retries,
            created_at=now_iso
        )

        # 2. Fast-path UDS socket broadcast (sub-0.1ms) if daemon is running
        publish_uds_sync(event_rec.model_dump(), socket_path=self.socket_path)

        return event_rec

    def poll_events(
        self,
        topic: Optional[str] = None,
        priority: Optional[EventPriority] = None,
        status: EventStatus = EventStatus.PENDING,
        limit: int = 50
    ) -> List[EventRecord]:
        query = "SELECT * FROM bus_events WHERE status = ?"
        params: List[Any] = [status.value]

        if topic:
            if "*" in topic:
                query += " AND topic LIKE ? ESCAPE '\\'"
                params.append(_topic_to_like_pattern(topic))
            else:
                query += " AND topic = ?"
                params.append(topic)

        if priority:
            query += " AND priority = ?"
            params.append(priority.value)

        query += """
            ORDER BY CASE priority
                WHEN 'CRITICAL' THEN 1
                WHEN 'HIGH' THEN 2
                WHEN 'NORMAL' THEN 3
                WHEN 'LOW' THEN 4
                ELSE 5
            END ASC, created_at ASC LIMIT ?
        """
        params.append(limit)

        conn = self.db.get_connection()
        try:
            rows = conn.execute(query, params).fetchall()
            return [EventRecord(**dict(r)) for r in rows]
        finally:
            conn.close()

    def claim_event(self, event_id: str, agent_name: str) -> bool:
        now_iso = get_current_utc_iso()
        with self.db.transaction() as conn:
            cursor = conn.execute(
                """
                UPDATE bus_events 
                SET status = 'CLAIMED', claimed_by = ?, claimed_at = ? 
                WHERE event_id = ? AND status = 'PENDING'
                """,
                (agent_name, now_iso, event_id)
            )
            return cursor.rowcount > 0

    def resolve_event(self, event_id: str) -> bool:
        now_iso = get_current_utc_iso()
        with self.db.transaction() as conn:
            cursor = conn.execute(
                """
                UPDATE bus_events 
                SET status = 'RESOLVED', resolved_at = ? 
                WHERE event_id = ? AND status IN ('PENDING', 'CLAIMED')
                """,
                (now_iso, event_id)
            )
            return cursor.rowcount > 0

    def claim_next_event(
        self,
        agent_name: str,
        topic: Optional[str] = None
    ) -> Optional[EventRecord]:
        """Atomically select and claim the highest-priority pending event."""
        query = "SELECT * FROM bus_events WHERE status = 'PENDING'"
        params: List[Any] = []
        if topic:
            if "*" in topic:
                query += " AND topic LIKE ? ESCAPE '\\'"
                params.append(_topic_to_like_pattern(topic))
            else:
                query += " AND topic = ?"
                params.append(topic)

        query += """
            ORDER BY CASE priority
                WHEN 'CRITICAL' THEN 1
                WHEN 'HIGH' THEN 2
                WHEN 'NORMAL' THEN 3
                WHEN 'LOW' THEN 4
                ELSE 5
            END ASC, created_at ASC LIMIT 1
        """

        now_iso = get_current_utc_iso()
        with self.db.transaction() as conn:
            row = conn.execute(query, params).fetchone()
            if not row:
                return None

            cursor = conn.execute(
                """
                UPDATE bus_events
                SET status = 'CLAIMED', claimed_by = ?, claimed_at = ?
                WHERE event_id = ? AND status = 'PENDING'
                """,
                (agent_name, now_iso, row["event_id"])
            )
            if cursor.rowcount == 0:
                return None

            data = dict(row)
            data["status"] = EventStatus.CLAIMED
            data["claimed_by"] = agent_name
            data["claimed_at"] = now_iso
            return EventRecord(**data)

    def nack_event(self, event_id: str, agent_name: Optional[str] = None) -> bool:
        """Release a claimed event back to PENDING, or DEAD_LETTER if max_retries exceeded."""
        with self.db.transaction() as conn:
            row = conn.execute(
                "SELECT status, claimed_by, nack_count, max_retries FROM bus_events WHERE event_id = ?",
                (event_id,),
            ).fetchone()
            if not row or row["status"] != EventStatus.CLAIMED.value:
                return False
            if agent_name is not None and row["claimed_by"] != agent_name:
                return False

            new_nack = (row["nack_count"] or 0) + 1
            max_retries = row["max_retries"] if row["max_retries"] is not None else 3
            if new_nack >= max_retries:
                conn.execute(
                    """
                    UPDATE bus_events
                    SET status = 'DEAD_LETTER', claimed_by = NULL, claimed_at = NULL, nack_count = ?
                    WHERE event_id = ? AND status = 'CLAIMED'
                    """,
                    (new_nack, event_id),
                )
            else:
                conn.execute(
                    """
                    UPDATE bus_events
                    SET status = 'PENDING', claimed_by = NULL, claimed_at = NULL, nack_count = ?
                    WHERE event_id = ? AND status = 'CLAIMED'
                    """,
                    (new_nack, event_id),
                )
            return True

    def reap_stale_claimed_events(self, claim_timeout_seconds: int = 300) -> int:
        """Recover CLAIMED events stuck beyond claim_timeout_seconds back to PENDING or DEAD_LETTER."""
        claim_timeout_seconds = max(0, int(claim_timeout_seconds))
        cutoff_dt = datetime.now(timezone.utc) - timedelta(seconds=claim_timeout_seconds)

        with self.db.transaction() as conn:
            rows = conn.execute(
                "SELECT event_id, claimed_at, created_at, nack_count, max_retries FROM bus_events WHERE status = 'CLAIMED'"
            ).fetchall()
            requeue_ids: List[Tuple[int, str]] = []
            dead_letter_ids: List[Tuple[int, str]] = []

            for row in rows:
                ts_str = row["claimed_at"] or row["created_at"]
                is_stale = False
                try:
                    ts_dt = parse_utc_iso(ts_str)
                    if ts_dt <= cutoff_dt:
                        is_stale = True
                except (ValueError, TypeError) as exc:
                    logger.warning("Invalid claimed_at/created_at on event %s: %s", row["event_id"], exc)
                    is_stale = True

                if not is_stale:
                    continue

                new_nack = (row["nack_count"] or 0) + 1
                max_retries = row["max_retries"] if row["max_retries"] is not None else 3
                if new_nack >= max_retries:
                    dead_letter_ids.append((new_nack, row["event_id"]))
                else:
                    requeue_ids.append((new_nack, row["event_id"]))

            recovered = 0
            if requeue_ids:
                conn.executemany(
                    "UPDATE bus_events SET status = 'PENDING', claimed_by = NULL, claimed_at = NULL, nack_count = ? WHERE event_id = ? AND status = 'CLAIMED'",
                    requeue_ids,
                )
                recovered += len(requeue_ids)
            if dead_letter_ids:
                conn.executemany(
                    "UPDATE bus_events SET status = 'DEAD_LETTER', claimed_by = NULL, claimed_at = NULL, nack_count = ? WHERE event_id = ? AND status = 'CLAIMED'",
                    dead_letter_ids,
                )
                recovered += len(dead_letter_ids)
            return recovered

    def expire_old_events(
        self,
        ttl_seconds: int = 3600,
        claim_timeout_seconds: Optional[int] = None,
    ) -> int:
        """Mark PENDING events older than ttl_seconds as EXPIRED, and optionally recover stale CLAIMED events."""
        ttl_seconds = max(0, int(ttl_seconds))
        cutoff_dt = datetime.now(timezone.utc) - timedelta(seconds=ttl_seconds)

        updated = 0
        with self.db.transaction() as conn:
            rows = conn.execute(
                "SELECT event_id, created_at FROM bus_events WHERE status = 'PENDING'"
            ).fetchall()
            expired_ids = []
            for row in rows:
                try:
                    created_dt = parse_utc_iso(row["created_at"])
                    if created_dt <= cutoff_dt:
                        expired_ids.append(row["event_id"])
                except (ValueError, TypeError) as exc:
                    logger.warning("Invalid created_at on event %s during expire: %s", row["event_id"], exc)
                    expired_ids.append(row["event_id"])

            for batch in _batched(expired_ids):
                placeholders = ",".join("?" for _ in batch)
                cursor = conn.execute(
                    f"UPDATE bus_events SET status = 'EXPIRED' WHERE event_id IN ({placeholders})",
                    batch,
                )
                updated += cursor.rowcount

        if claim_timeout_seconds is not None:
            updated += self.reap_stale_claimed_events(claim_timeout_seconds=claim_timeout_seconds)

        return updated

    def purge_resolved_events(self, older_than_seconds: int = 86400) -> int:
        """Delete RESOLVED and EXPIRED events older than older_than_seconds."""
        older_than_seconds = max(0, int(older_than_seconds))
        cutoff_dt = datetime.now(timezone.utc) - timedelta(seconds=older_than_seconds)

        with self.db.transaction() as conn:
            rows = conn.execute(
                "SELECT event_id, resolved_at, created_at FROM bus_events WHERE status IN ('RESOLVED', 'EXPIRED')"
            ).fetchall()
            purge_ids = []
            for row in rows:
                ts_str = row["resolved_at"] or row["created_at"]
                try:
                    ts_dt = parse_utc_iso(ts_str)
                    if ts_dt <= cutoff_dt:
                        purge_ids.append(row["event_id"])
                except (ValueError, TypeError) as exc:
                    logger.warning("Invalid timestamp on event %s during purge: %s", row["event_id"], exc)
                    purge_ids.append(row["event_id"])

            if not purge_ids:
                return 0
            deleted = 0
            for batch in _batched(purge_ids):
                placeholders = ",".join("?" for _ in batch)
                cursor = conn.execute(
                    f"DELETE FROM bus_events WHERE event_id IN ({placeholders})",
                    batch,
                )
                deleted += cursor.rowcount
            return deleted

    # ==========================================
    # 5. Agent Heartbeats & Telemetry
    # ==========================================

