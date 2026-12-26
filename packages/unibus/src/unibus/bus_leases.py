"""Distributed Work Mutex Leases & Race Detection Mixin for UniBus."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

from unibus.bus_events import _batched
from unibus.config import DEFAULT_LEASE_TTL_SECONDS, MAX_LEASE_TTL_SECONDS
from unibus.models import ViewClock, WorkLeaseRecord, parse_utc_iso

logger = logging.getLogger(__name__)


class _BusLeasesMixin:
    """File and task work-mutex lease operations."""

    def acquire_lease(
        self,
        resource_id: str,
        owner_agent: str,
        ttl_seconds: int = DEFAULT_LEASE_TTL_SECONDS,
        metadata: Optional[Dict[str, Any]] = None,
        scope: str = "global",
    ) -> Tuple[bool, Optional[WorkLeaseRecord], str]:
        ttl_seconds = max(1, min(int(ttl_seconds), MAX_LEASE_TTL_SECONDS))
        now_dt = datetime.now(timezone.utc)
        now_iso = now_dt.isoformat()
        exp_dt = now_dt + timedelta(seconds=ttl_seconds)
        exp_iso = exp_dt.isoformat()

        with self.db.transaction() as conn:
            existing = conn.execute(
                "SELECT * FROM work_leases WHERE resource_id = ?",
                (resource_id,)
            ).fetchone()

            preserved_meta_json: Optional[str] = None
            if existing:
                cur_owner = existing["owner_agent"]
                cur_exp_str = existing["expires_at"]
                try:
                    cur_exp_dt = parse_utc_iso(cur_exp_str)
                    is_active = now_dt <= cur_exp_dt
                except (ValueError, TypeError) as exc:
                    logger.warning("Invalid expires_at on lease %s: %s", resource_id, exc)
                    cur_exp_dt = now_dt
                    is_active = False

                if is_active and cur_owner != owner_agent:
                    remaining = (cur_exp_dt - now_dt).total_seconds()
                    rec = WorkLeaseRecord(**dict(existing))
                    return False, rec, f"Resource locked by '{cur_owner}' for another {remaining:.1f}s"

                if cur_owner == owner_agent and metadata is None:
                    preserved_meta_json = existing["metadata_json"]

            meta_json = preserved_meta_json if preserved_meta_json is not None else json.dumps(metadata or {})

            conn.execute(
                """
                INSERT INTO work_leases (resource_id, owner_agent, acquired_at, expires_at, ttl_seconds, scope, metadata_json)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(resource_id) DO UPDATE SET
                    owner_agent = excluded.owner_agent,
                    acquired_at = excluded.acquired_at,
                    expires_at = excluded.expires_at,
                    ttl_seconds = excluded.ttl_seconds,
                    scope = excluded.scope,
                    metadata_json = excluded.metadata_json
                """,
                (resource_id, owner_agent, now_iso, exp_iso, ttl_seconds, scope, meta_json)
            )

        new_rec = WorkLeaseRecord(
            resource_id=resource_id,
            owner_agent=owner_agent,
            acquired_at=now_iso,
            expires_at=exp_iso,
            ttl_seconds=ttl_seconds,
            scope=scope,
            metadata_json=meta_json
        )
        return True, new_rec, "Lease acquired successfully"

    def acquire_leveled_lease(
        self,
        resource_id: str,
        owner_agent: str,
        *,
        level: int = 0,
        held_levels: Optional[List[int]] = None,
        ttl_seconds: int = DEFAULT_LEASE_TTL_SECONDS,
        metadata: Optional[Dict[str, Any]] = None,
        scope: str = "global",
    ) -> Tuple[bool, Optional[WorkLeaseRecord], str]:
        """Acquire a lease only if `level` strictly exceeds all `held_levels` (deadlock-free)."""
        if held_levels and level <= max(held_levels):
            return (
                False,
                None,
                f"LEASE_ORDER_VIOLATION: requested level {level} must exceed held levels {held_levels}",
            )
        merged_meta = dict(metadata or {})
        merged_meta["lock_level"] = level
        return self.acquire_lease(
            resource_id=resource_id,
            owner_agent=owner_agent,
            ttl_seconds=ttl_seconds,
            metadata=merged_meta,
            scope=scope,
        )

    @staticmethod
    def detect_concurrent_write_race(
        *,
        prior_agent: str,
        prior_seq: int,
        prior_writes: bool,
        current_writes: bool,
        current_view: ViewClock,
    ) -> bool:
        """Check whether two accesses conflict without a happens-before edge in `current_view`."""
        return ViewClock.has_write_race(
            prior_agent=prior_agent,
            prior_seq=prior_seq,
            prior_writes=prior_writes,
            current_writes=current_writes,
            current_view=current_view,
        )

    def release_lease(
        self,
        resource_id: str,
        owner_agent: Optional[str] = None,
        force: bool = False,
    ) -> bool:
        with self.db.transaction() as conn:
            query = "DELETE FROM work_leases WHERE resource_id = ?"
            params: List[Any] = [resource_id]
            if not force and owner_agent is not None:
                query += " AND owner_agent = ?"
                params.append(owner_agent)
            cursor = conn.execute(query, params)
            return cursor.rowcount > 0

    def renew_lease(
        self,
        resource_id: str,
        owner_agent: str,
        ttl_seconds: int = DEFAULT_LEASE_TTL_SECONDS
    ) -> Tuple[bool, Optional[WorkLeaseRecord], str]:
        """Atomically extend an active lease only if still owned by owner_agent and unexpired."""
        ttl_seconds = max(1, min(int(ttl_seconds), MAX_LEASE_TTL_SECONDS))
        now_dt = datetime.now(timezone.utc)
        new_exp_iso = (now_dt + timedelta(seconds=ttl_seconds)).isoformat()

        with self.db.transaction() as conn:
            existing = conn.execute(
                "SELECT * FROM work_leases WHERE resource_id = ?",
                (resource_id,)
            ).fetchone()
            if not existing:
                return False, None, "Lease not found"

            rec = WorkLeaseRecord(**dict(existing))
            if existing["owner_agent"] != owner_agent:
                return False, rec, f"Lease owned by '{existing['owner_agent']}'"

            try:
                cur_exp_dt = parse_utc_iso(existing["expires_at"])
                is_active = now_dt <= cur_exp_dt
            except (ValueError, TypeError) as exc:
                logger.warning("Invalid expires_at on lease %s during renew: %s", resource_id, exc)
                is_active = False

            if not is_active:
                return False, rec, "Lease already expired"

            conn.execute(
                """
                UPDATE work_leases
                SET expires_at = ?, ttl_seconds = ?
                WHERE resource_id = ? AND owner_agent = ?
                """,
                (new_exp_iso, ttl_seconds, resource_id, owner_agent)
            )
            updated = WorkLeaseRecord(
                resource_id=rec.resource_id,
                owner_agent=rec.owner_agent,
                acquired_at=rec.acquired_at,
                expires_at=new_exp_iso,
                ttl_seconds=ttl_seconds,
                scope=rec.scope,
                metadata_json=rec.metadata_json,
            )
            return True, updated, "Lease renewed successfully"

    def list_leases(self, active_only: bool = True) -> List[WorkLeaseRecord]:
        conn = self.db.get_connection()
        try:
            rows = conn.execute("SELECT * FROM work_leases ORDER BY acquired_at DESC").fetchall()
            leases = [WorkLeaseRecord(**dict(r)) for r in rows]
            if active_only:
                leases = [lease for lease in leases if not lease.is_expired()]
            return leases
        finally:
            conn.close()

    def reap_expired_leases(self) -> int:
        now_dt = datetime.now(timezone.utc)
        with self.db.transaction() as conn:
            rows = conn.execute("SELECT resource_id, expires_at FROM work_leases").fetchall()
            expired_ids = []
            for row in rows:
                try:
                    exp_dt = parse_utc_iso(row["expires_at"])
                    if now_dt > exp_dt:
                        expired_ids.append(row["resource_id"])
                except (ValueError, TypeError) as exc:
                    logger.warning("Invalid expires_at on lease %s during reap: %s", row["resource_id"], exc)
                    expired_ids.append(row["resource_id"])

            if not expired_ids:
                return 0
            deleted = 0
            for batch in _batched(expired_ids):
                placeholders = ",".join("?" for _ in batch)
                cursor = conn.execute(
                    f"DELETE FROM work_leases WHERE resource_id IN ({placeholders})",
                    batch,
                )
                deleted += cursor.rowcount
            return deleted

    # ==========================================
    # 4. Priority Event Queue & Real-Time Broadcast
    # ==========================================

