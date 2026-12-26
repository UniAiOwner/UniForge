"""Mesh Envelopes & Shared Blackboard Mixin for UniBus."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from unibus.bus_events import _batched
from unibus.models import BlackboardEntry, EventPriority, MeshEnvelope, get_current_utc_iso, parse_utc_iso

logger = logging.getLogger(__name__)


class _BusMeshMixin:
    """Mesh envelope publishing and blackboard operations."""

    def publish_mesh_envelope(
        self,
        envelope: MeshEnvelope,
        priority: EventPriority = EventPriority.NORMAL,
    ) -> Dict[str, Any]:
        """Publish a loop-bounded, deduplicated MeshEnvelope onto UniBus."""
        if not envelope.can_propagate():
            logger.warning(
                "Mesh loop guard dropped %s from %s (hop %s > max %s, trace=%s)",
                envelope.topic,
                envelope.source_pillar,
                envelope.hop_count,
                envelope.max_hops,
                envelope.trace_id,
            )
            return {
                "accepted": False,
                "reason": "LOOP_GUARD_DROPPED",
                "trace_id": envelope.trace_id,
                "hop_count": envelope.hop_count,
            }

        now_iso = get_current_utc_iso()
        with self.db.transaction() as conn:
            existing = conn.execute(
                "SELECT idempotency_key FROM mesh_dedup WHERE idempotency_key = ?",
                (envelope.idempotency_key,),
            ).fetchone()
            if existing is not None:
                return {
                    "accepted": False,
                    "reason": "DUPLICATE_IDEMPOTENCY_KEY",
                    "idempotency_key": envelope.idempotency_key,
                    "trace_id": envelope.trace_id,
                }
            conn.execute(
                """
                INSERT INTO mesh_dedup (idempotency_key, trace_id, topic, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (envelope.idempotency_key, envelope.trace_id, envelope.topic, now_iso),
            )

        evt = self.publish_event(
            topic=envelope.topic,
            payload=envelope.model_dump(),
            priority=priority,
        )
        return {
            "accepted": True,
            "reason": "PUBLISHED",
            "event_id": evt.event_id,
            "trace_id": envelope.trace_id,
            "hop_count": envelope.hop_count,
        }

    def upsert_blackboard(
        self,
        *,
        mission_id: str,
        pillar: str,
        status: str,
        intent_why: str,
        hypothesis: str = "",
        affected_paths: Optional[List[str]] = None,
        blocking_reason: Optional[str] = None,
        trace_id: Optional[str] = None,
        ttl_seconds: int = 300,
    ) -> BlackboardEntry:
        """Upsert a pillar's live working context & intent on the shared blackboard."""
        entry_id = f"{mission_id}:{pillar}"
        now_dt = datetime.now(timezone.utc)
        now_iso = now_dt.isoformat()
        exp_iso = (now_dt + timedelta(seconds=max(1, int(ttl_seconds)))).isoformat()
        paths_json = json.dumps(affected_paths or [])

        with self.db.transaction() as conn:
            conn.execute(
                """
                INSERT INTO mesh_blackboard (
                    entry_id, mission_id, pillar, status, intent_why, hypothesis,
                    affected_paths_json, blocking_reason, trace_id, ttl_seconds,
                    expires_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(entry_id) DO UPDATE SET
                    status = excluded.status,
                    intent_why = excluded.intent_why,
                    hypothesis = excluded.hypothesis,
                    affected_paths_json = excluded.affected_paths_json,
                    blocking_reason = excluded.blocking_reason,
                    trace_id = excluded.trace_id,
                    ttl_seconds = excluded.ttl_seconds,
                    expires_at = excluded.expires_at,
                    updated_at = excluded.updated_at
                """,
                (
                    entry_id,
                    mission_id,
                    pillar,
                    status,
                    intent_why,
                    hypothesis,
                    paths_json,
                    blocking_reason,
                    trace_id,
                    int(ttl_seconds),
                    exp_iso,
                    now_iso,
                ),
            )

        return BlackboardEntry(
            entry_id=entry_id,
            mission_id=mission_id,
            pillar=pillar,
            status=status,
            intent_why=intent_why,
            hypothesis=hypothesis,
            affected_paths_json=paths_json,
            blocking_reason=blocking_reason,
            trace_id=trace_id,
            ttl_seconds=int(ttl_seconds),
            expires_at=exp_iso,
            updated_at=now_iso,
        )

    def read_blackboard(
        self,
        *,
        mission_id: Optional[str] = None,
        pillar: Optional[str] = None,
        active_only: bool = True,
    ) -> List[BlackboardEntry]:
        """Read live working context across pillars from the shared blackboard."""
        clauses: List[str] = []
        params: List[Any] = []
        if mission_id is not None:
            clauses.append("mission_id = ?")
            params.append(mission_id)
        if pillar is not None:
            clauses.append("pillar = ?")
            params.append(pillar)
        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""

        conn = self.db.get_connection()
        try:
            rows = conn.execute(
                f"SELECT * FROM mesh_blackboard {where_sql} ORDER BY updated_at DESC",
                tuple(params),
            ).fetchall()
            entries = [BlackboardEntry(**dict(r)) for r in rows]
            if active_only:
                entries = [e for e in entries if not e.is_expired()]
            return entries
        finally:
            conn.close()

    def reap_expired_blackboard(self) -> int:
        """Delete expired entries from mesh_blackboard."""
        with self.db.transaction() as conn:
            rows = conn.execute("SELECT entry_id, expires_at FROM mesh_blackboard").fetchall()
            expired_ids = []
            for row in rows:
                try:
                    if datetime.now(timezone.utc) > parse_utc_iso(row["expires_at"]):
                        expired_ids.append(row["entry_id"])
                except (ValueError, TypeError) as exc:
                    logger.warning("Invalid expires_at on blackboard entry %s: %s", row["entry_id"], exc)
                    expired_ids.append(row["entry_id"])
            if not expired_ids:
                return 0
            deleted = 0
            for batch in _batched(expired_ids):
                placeholders = ",".join("?" for _ in batch)
                cur = conn.execute(
                    f"DELETE FROM mesh_blackboard WHERE entry_id IN ({placeholders})",
                    batch,
                )
                deleted += cur.rowcount
            return deleted
