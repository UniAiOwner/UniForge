"""UF-MA-06: Append-Only Agent Turn Ledger (Observability & Evidence Subsystem).

Records complete turn lifecycles:
Task -> Agent -> Turn -> Decisions -> Tool Calls -> File Changes -> Digests -> Tests -> Governance References -> Final Status.

Authority Boundary:
    The Agent Turn Ledger is strictly an observability and evidence subsystem.
    It NEVER approves tasks, unblocks workstreams, signs credentials, promotes skills,
    or mutates canonical governance state.
"""

from __future__ import annotations

import sqlite3
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from unigov.turn_ledger_models import (
    GENESIS_HASH,
    MAX_EVENT_PAYLOAD_BYTES,
    TURN_LEDGER_SCHEMA_VERSION,
    VALID_TRANSITIONS,
    EventType,
    TurnLedgerError,
    TurnStatus,
    canonical_json,
    compute_event_hash,
    redact_secrets,
)
from unigov.turn_ledger_queries import TurnLedgerQueryMixin


class AgentTurnLedger(TurnLedgerQueryMixin):
    """Durable, append-only SQLite WAL ledger for agent turn execution traces."""

    def __init__(self, db_path: Path, *, workspace_root: Optional[Path] = None) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.workspace_root = Path(workspace_root).resolve() if workspace_root else None
        self._lock = threading.RLock()
        self._ensure_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=10.0, isolation_level=None)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA busy_timeout=5000")
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA foreign_keys=ON")
        return conn

    def _ensure_schema(self) -> None:
        with self._lock:
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE")
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS turn_ledger_schema_version (
                        version INTEGER PRIMARY KEY,
                        applied_at TEXT NOT NULL
                    )
                    """
                )
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS agent_turns (
                        turn_id TEXT PRIMARY KEY,
                        task_id TEXT NOT NULL,
                        execution_id TEXT NOT NULL,
                        agent_id TEXT NOT NULL,
                        parent_turn_id TEXT,
                        status TEXT NOT NULL,
                        started_at TEXT NOT NULL,
                        ended_at TEXT,
                        summary_json TEXT NOT NULL DEFAULT '{}'
                    )
                    """
                )
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS turn_events (
                        seq_id INTEGER PRIMARY KEY AUTOINCREMENT,
                        event_id TEXT NOT NULL UNIQUE,
                        turn_id TEXT NOT NULL,
                        event_type TEXT NOT NULL,
                        idempotency_key TEXT UNIQUE,
                        payload_json TEXT NOT NULL,
                        prev_event_hash TEXT NOT NULL,
                        event_hash TEXT NOT NULL,
                        created_at TEXT NOT NULL,
                        FOREIGN KEY(turn_id) REFERENCES agent_turns(turn_id)
                    )
                    """
                )
                conn.execute(
                    "CREATE INDEX IF NOT EXISTS idx_turn_events_turn_seq ON turn_events(turn_id, seq_id)"
                )
                row = conn.execute(
                    "SELECT version FROM turn_ledger_schema_version WHERE version = ?",
                    (TURN_LEDGER_SCHEMA_VERSION,),
                ).fetchone()
                if row is None:
                    conn.execute(
                        "INSERT INTO turn_ledger_schema_version (version, applied_at) VALUES (?, ?)",
                        (TURN_LEDGER_SCHEMA_VERSION, datetime.now(timezone.utc).isoformat()),
                    )
                conn.execute("COMMIT")
            except Exception:
                if conn.in_transaction:
                    conn.execute("ROLLBACK")
                raise
            finally:
                conn.close()

    def _confine_path(self, raw_path: str) -> str:
        clean = (raw_path or "").strip()
        if not clean:
            raise TurnLedgerError("File path cannot be empty.")
        p = Path(clean)
        if ".." in p.parts:
            raise TurnLedgerError(f"Path traversal rejected: {raw_path}")
        if self.workspace_root is not None:
            resolved = (self.workspace_root / p).resolve() if not p.is_absolute() else p.resolve()
            try:
                rel = resolved.relative_to(self.workspace_root)
            except ValueError as exc:
                raise TurnLedgerError(
                    f"Path '{raw_path}' escapes workspace_root '{self.workspace_root}'."
                ) from exc
            return str(rel)
        if p.is_absolute():
            raise TurnLedgerError(f"Absolute path rejected without workspace_root confinement: {raw_path}")
        return str(p)

    def start_turn(
        self,
        *,
        task_id: str,
        execution_id: str,
        agent_id: str,
        parent_turn_id: Optional[str] = None,
        turn_id: Optional[str] = None,
        summary: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Start a new agent turn record in RUNNING status."""
        if not task_id.strip() or not execution_id.strip() or not agent_id.strip():
            raise TurnLedgerError("task_id, execution_id, and agent_id are required.")
        tid = turn_id or f"turn-{uuid.uuid4().hex[:14]}"
        now_iso = datetime.now(timezone.utc).isoformat()
        safe_summary = canonical_json(redact_secrets(summary or {}))

        with self._lock:
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE")
                conn.execute(
                    """
                    INSERT INTO agent_turns (
                        turn_id, task_id, execution_id, agent_id, parent_turn_id, status, started_at, summary_json
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        tid,
                        task_id.strip(),
                        execution_id.strip(),
                        agent_id.strip(),
                        parent_turn_id,
                        TurnStatus.RUNNING.value,
                        now_iso,
                        safe_summary,
                    ),
                )
                conn.execute("COMMIT")
                row = conn.execute("SELECT * FROM agent_turns WHERE turn_id = ?", (tid,)).fetchone()
                return dict(row)
            except sqlite3.IntegrityError as exc:
                if conn.in_transaction:
                    conn.execute("ROLLBACK")
                raise TurnLedgerError(f"Turn '{tid}' already exists.") from exc
            except Exception:
                if conn.in_transaction:
                    conn.execute("ROLLBACK")
                raise
            finally:
                conn.close()

    def append_event(
        self,
        *,
        turn_id: str,
        event_type: EventType,
        payload: Dict[str, Any],
        idempotency_key: Optional[str] = None,
        event_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Append a hash-chained, secret-redacted event to an existing turn."""
        if not isinstance(payload, dict):
            raise TurnLedgerError("Event payload must be a dict.")
        redacted = redact_secrets(payload)
        payload_json = canonical_json(redacted)
        if len(payload_json.encode("utf-8")) > MAX_EVENT_PAYLOAD_BYTES:
            raise TurnLedgerError(
                f"Event payload exceeds {MAX_EVENT_PAYLOAD_BYTES} bytes limit."
            )

        eid = event_id or f"evt-{uuid.uuid4().hex[:14]}"
        now_iso = datetime.now(timezone.utc).isoformat()

        with self._lock:
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE")
                turn_row = conn.execute(
                    "SELECT turn_id FROM agent_turns WHERE turn_id = ?", (turn_id,)
                ).fetchone()
                if turn_row is None:
                    raise TurnLedgerError(f"Turn '{turn_id}' not found.")

                if idempotency_key is not None:
                    existing = conn.execute(
                        "SELECT * FROM turn_events WHERE idempotency_key = ?",
                        (idempotency_key,),
                    ).fetchone()
                    if existing is not None:
                        conn.execute("COMMIT")
                        return dict(existing)

                last_row = conn.execute(
                    "SELECT event_hash FROM turn_events WHERE turn_id = ? ORDER BY seq_id DESC LIMIT 1",
                    (turn_id,),
                ).fetchone()
                prev_hash = str(last_row["event_hash"]) if last_row else GENESIS_HASH
                evt_hash = compute_event_hash(
                    prev_hash, eid, turn_id, event_type.value, payload_json
                )

                conn.execute(
                    """
                    INSERT INTO turn_events (
                        event_id, turn_id, event_type, idempotency_key, payload_json,
                        prev_event_hash, event_hash, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        eid,
                        turn_id,
                        event_type.value,
                        idempotency_key,
                        payload_json,
                        prev_hash,
                        evt_hash,
                        now_iso,
                    ),
                )
                conn.execute("COMMIT")
                row = conn.execute(
                    "SELECT * FROM turn_events WHERE event_id = ?", (eid,)
                ).fetchone()
                return dict(row)
            except sqlite3.IntegrityError as exc:
                if conn.in_transaction:
                    conn.execute("ROLLBACK")
                raise TurnLedgerError(f"Duplicate event_id '{eid}': {exc}") from exc
            except Exception:
                if conn.in_transaction:
                    conn.execute("ROLLBACK")
                raise
            finally:
                conn.close()

    def record_decision(
        self,
        *,
        turn_id: str,
        decision_id: str,
        decision_type: str,
        summary: str,
        evidence_refs: Optional[List[str]] = None,
        provenance: str = "",
        outcome: str = "",
        status: str = "RECORDED",
        idempotency_key: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Record an agent decision event."""
        return self.append_event(
            turn_id=turn_id,
            event_type=EventType.DECISION,
            idempotency_key=idempotency_key,
            payload={
                "decision_id": decision_id,
                "decision_type": decision_type,
                "summary": summary,
                "evidence_refs": list(evidence_refs or []),
                "provenance": provenance,
                "outcome": outcome,
                "status": status,
            },
        )

    def record_tool_call(
        self,
        *,
        turn_id: str,
        tool_id: str,
        invocation_id: str,
        input_summary: Dict[str, Any],
        output_summary: Dict[str, Any],
        status: str,
        error_class: Optional[str] = None,
        artifact_refs: Optional[List[str]] = None,
        started_at: Optional[str] = None,
        ended_at: Optional[str] = None,
        idempotency_key: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Record a tool invocation event."""
        now_iso = datetime.now(timezone.utc).isoformat()
        return self.append_event(
            turn_id=turn_id,
            event_type=EventType.TOOL_CALL,
            idempotency_key=idempotency_key,
            payload={
                "tool_id": tool_id,
                "invocation_id": invocation_id,
                "input_summary": input_summary,
                "output_summary": output_summary,
                "status": status,
                "error_class": error_class,
                "artifact_refs": list(artifact_refs or []),
                "started_at": started_at or now_iso,
                "ended_at": ended_at or now_iso,
            },
        )

    def record_file_change(
        self,
        *,
        turn_id: str,
        file_path: str,
        change_type: str,
        before_digest: Optional[str] = None,
        after_digest: Optional[str] = None,
        artifact_ref: Optional[str] = None,
        verification_status: str = "UNVERIFIED",
        idempotency_key: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Record a workspace-confined file mutation event."""
        confined = self._confine_path(file_path)
        return self.append_event(
            turn_id=turn_id,
            event_type=EventType.FILE_CHANGE,
            idempotency_key=idempotency_key,
            payload={
                "file_path": confined,
                "change_type": change_type,
                "before_digest": before_digest,
                "after_digest": after_digest,
                "artifact_ref": artifact_ref,
                "verification_status": verification_status,
            },
        )

    def record_test_run(
        self,
        *,
        turn_id: str,
        suite_id: str,
        command: str,
        passed: int,
        failed: int,
        skipped: int,
        environment: str = "",
        result_digest: str = "",
        verification_status: str = "PASSED",
        idempotency_key: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Record a test execution event."""
        return self.append_event(
            turn_id=turn_id,
            event_type=EventType.TEST_RUN,
            idempotency_key=idempotency_key,
            payload={
                "suite_id": suite_id,
                "command": command,
                "passed": int(passed),
                "failed": int(failed),
                "skipped": int(skipped),
                "environment": environment,
                "result_digest": result_digest,
                "verification_status": verification_status,
            },
        )

    def record_governance_ref(
        self,
        *,
        turn_id: str,
        approval_request_id: Optional[str],
        credential_id: Optional[str],
        verification_outcome: str,
        audit_event_refs: Optional[List[str]] = None,
        idempotency_key: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Record a read-only reference to an authoritative UniGov event (never grants approval)."""
        return self.append_event(
            turn_id=turn_id,
            event_type=EventType.GOVERNANCE_REF,
            idempotency_key=idempotency_key,
            payload={
                "approval_request_id": approval_request_id,
                "credential_id": credential_id,
                "verification_outcome": verification_outcome,
                "audit_event_refs": list(audit_event_refs or []),
                "authoritative": False,
            },
        )

    def transition_turn(
        self,
        *,
        turn_id: str,
        target_status: TurnStatus,
        reason: str = "",
    ) -> Dict[str, Any]:
        """Transition a turn to a valid target status and append a STATUS_CHANGE event."""
        with self._lock:
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE")
                row = conn.execute(
                    "SELECT * FROM agent_turns WHERE turn_id = ?", (turn_id,)
                ).fetchone()
                if row is None:
                    raise TurnLedgerError(f"Turn '{turn_id}' not found.")
                current = TurnStatus(row["status"])
                if target_status not in VALID_TRANSITIONS[current]:
                    raise TurnLedgerError(
                        f"INVALID_TURN_TRANSITION: {current.value} -> {target_status.value}"
                    )
                ended_at = (
                    datetime.now(timezone.utc).isoformat()
                    if target_status in (TurnStatus.COMPLETED, TurnStatus.FAILED)
                    else row["ended_at"]
                )
                conn.execute(
                    "UPDATE agent_turns SET status = ?, ended_at = ? WHERE turn_id = ?",
                    (target_status.value, ended_at, turn_id),
                )
                conn.execute("COMMIT")
            except Exception:
                if conn.in_transaction:
                    conn.execute("ROLLBACK")
                raise
            finally:
                conn.close()

            self.append_event(
                turn_id=turn_id,
                event_type=EventType.STATUS_CHANGE,
                payload={"from": current.value, "to": target_status.value, "reason": reason},
            )
            updated = self.get_turn(turn_id)
            if updated is None:
                raise RuntimeError(f"Turn '{turn_id}' disappeared after transition")
            return updated

    def recover_interrupted_turns(self) -> List[str]:
        """Mark stale RUNNING turns as INTERRUPTED and append a RECOVERY event."""
        recovered: List[str] = []
        with self._lock:
            conn = self._connect()
            try:
                rows = conn.execute(
                    "SELECT turn_id FROM agent_turns WHERE status = ? ORDER BY started_at ASC",
                    (TurnStatus.RUNNING.value,),
                ).fetchall()
            finally:
                conn.close()

        for row in rows:
            tid = str(row["turn_id"])
            self.transition_turn(
                turn_id=tid,
                target_status=TurnStatus.INTERRUPTED,
                reason="Process interrupted; marked INTERRUPTED on recovery.",
            )
            self.append_event(
                turn_id=tid,
                event_type=EventType.RECOVERY,
                payload={"action": "MARK_INTERRUPTED_ON_STARTUP"},
            )
            recovered.append(tid)
        return recovered


__all__ = [
    "AgentTurnLedger",
    "EventType",
    "GENESIS_HASH",
    "MAX_EVENT_PAYLOAD_BYTES",
    "TURN_LEDGER_SCHEMA_VERSION",
    "TurnLedgerError",
    "TurnStatus",
    "redact_secrets",
]
