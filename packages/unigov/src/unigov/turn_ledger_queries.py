"""Read-only query and hash-chain integrity verification mixin for AgentTurnLedger."""

from __future__ import annotations

import sqlite3
from typing import Any, Dict, List, Optional, Tuple

from unigov.turn_ledger_models import GENESIS_HASH, TurnStatus, compute_event_hash


class TurnLedgerQueryMixin:
    """Mixin providing read-only turn/event queries and cryptographic chain verification."""

    def _connect(self) -> sqlite3.Connection:
        raise NotImplementedError("Subclasses must implement _connect()")

    def get_turn(self, turn_id: str) -> Optional[Dict[str, Any]]:
        """Fetch a single turn record by ID, or None if not found."""
        conn = self._connect()
        try:
            row = conn.execute("SELECT * FROM agent_turns WHERE turn_id = ?", (turn_id,)).fetchone()
            return dict(row) if row is not None else None
        finally:
            conn.close()

    def list_turns(
        self,
        *,
        task_id: Optional[str] = None,
        status: Optional[TurnStatus] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> List[Dict[str, Any]]:
        """List turn records with optional task_id and status filters."""
        clauses: List[str] = []
        params: List[Any] = []
        if task_id is not None:
            clauses.append("task_id = ?")
            params.append(task_id)
        if status is not None:
            clauses.append("status = ?")
            params.append(status.value)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        conn = self._connect()
        try:
            rows = conn.execute(
                f"SELECT * FROM agent_turns {where} ORDER BY started_at DESC LIMIT ? OFFSET ?",
                (*params, max(1, min(limit, 500)), max(0, offset)),
            ).fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()

    def list_events(
        self,
        turn_id: str,
        *,
        limit: int = 50,
        offset: int = 0,
    ) -> List[Dict[str, Any]]:
        """List ordered events belonging to a turn."""
        conn = self._connect()
        try:
            rows = conn.execute(
                "SELECT * FROM turn_events WHERE turn_id = ? ORDER BY seq_id ASC LIMIT ? OFFSET ?",
                (turn_id, max(1, min(limit, 500)), max(0, offset)),
            ).fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()

    def verify_turn_integrity(self, turn_id: str) -> Tuple[bool, str]:
        """Recompute SHA-256 hash chain for all events in a turn."""
        conn = self._connect()
        try:
            turn = conn.execute("SELECT turn_id FROM agent_turns WHERE turn_id = ?", (turn_id,)).fetchone()
            if turn is None:
                return False, "TURN_NOT_FOUND"
            rows = conn.execute(
                "SELECT * FROM turn_events WHERE turn_id = ? ORDER BY seq_id ASC",
                (turn_id,),
            ).fetchall()
        finally:
            conn.close()

        expected_prev = GENESIS_HASH
        for row in rows:
            if row["prev_event_hash"] != expected_prev:
                return False, f"BROKEN_CHAIN_AT_SEQ_{row['seq_id']}"
            recomputed = compute_event_hash(
                row["prev_event_hash"],
                row["event_id"],
                row["turn_id"],
                row["event_type"],
                row["payload_json"],
            )
            if recomputed != row["event_hash"]:
                return False, f"HASH_MISMATCH_AT_SEQ_{row['seq_id']}"
            expected_prev = recomputed
        return True, f"CHAIN_VALID ({len(rows)} events)"


__all__ = ["TurnLedgerQueryMixin"]
