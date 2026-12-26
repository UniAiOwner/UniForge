"""
UPIS Phase 6.1: Cryptographic Event Authenticity, Key Provider Abstraction,
Replay Protection, Bounded Retries & Explicit Lifecycle State Machine.

Security guarantees:
- Zero hardcoded private keys or shared secrets in source code.
- Supports asymmetric Ed25519 (`cryptography`) and symmetric `HMAC-SHA256` with
  constant-time digest comparison (`hmac.compare_digest`).
- Enforces key active window `[not_before, expires_at]`, key rotation by `key_id`,
  source-module ownership checks, and durable key revocation.
- Enforces replay protection via `payload_hash`, timestamp window, `idempotency_key` /
  `event_id` deduplication, and optional monotonic `sequence_number` tracking.
"""

from __future__ import annotations

import json
import sqlite3
from datetime import UTC, datetime
from typing import Any, Callable

from unimemory.db import db_transaction
from unimemory.models import EventProcessingResult, UpisEventEnvelope
from unimemory.project_intelligence.event_key_providers import (
    ALLOWED_KEY_TRANSITIONS,
    KEY_LIFECYCLE_STATES,
    EventKeyProvider,
    ExternalKmsKeyProvider,
    InMemoryKeyProvider,
    KeyMetadata,
    KeyProviderError,
    KeyProviderHealth,
    KeyProviderUnavailableError,
    LocalFileKeyProvider,
    SigningKeyRecord,
    inspect_provider_health,
    inspect_provider_keys,
)
from unimemory.project_intelligence.event_signing import (
    REGISTERED_EVENT_TYPES,
    build_signing_preimage,
    compute_payload_hash,
    sign_event_envelope,
)
from unimemory.project_intelligence.event_verification import (
    verify_envelope_signature,
    verify_replay_and_schema,
)

__all__ = [
    "ALLOWED_KEY_TRANSITIONS",
    "KEY_LIFECYCLE_STATES",
    "REGISTERED_EVENT_TYPES",
    "EventKeyProvider",
    "EventSecurityProcessor",
    "ExternalKmsKeyProvider",
    "InMemoryKeyProvider",
    "KeyMetadata",
    "KeyProviderError",
    "KeyProviderHealth",
    "KeyProviderUnavailableError",
    "LocalFileKeyProvider",
    "SigningKeyRecord",
    "build_signing_preimage",
    "compute_payload_hash",
    "inspect_provider_health",
    "inspect_provider_keys",
    "sign_event_envelope",
]


class EventSecurityProcessor:
    """
    Validates authenticity, schema, replay/idempotency, and project bounds
    for incoming ecosystem events before passing them to domain handlers.
    """

    def __init__(
        self,
        conn: sqlite3.Connection,
        key_provider: EventKeyProvider,
        *,
        max_event_age_seconds: int = 3600,
        max_retries: int = 3,
        authorized_projects: set[str] | None = None,
    ) -> None:
        self.conn = conn
        self.key_provider = key_provider
        self.max_event_age_seconds = max_event_age_seconds
        self.max_retries = max_retries
        self.authorized_projects = authorized_projects

    def revoke_key(self, key_id: str, *, reason: str = "manual_revocation", revoked_by: str = "founder") -> None:
        now_iso = datetime.now(UTC).isoformat()
        with db_transaction(self.conn, immediate=True):
            self.conn.execute(
                """
                INSERT OR REPLACE INTO upis_event_key_revocations (key_id, reason, revoked_by, revoked_at)
                VALUES (?, ?, ?, ?)
                """,
                (key_id, reason, revoked_by, now_iso),
            )

    def _is_key_revoked_in_db(self, key_id: str) -> bool:
        row = self.conn.execute(
            "SELECT 1 FROM upis_event_key_revocations WHERE key_id = ?",
            (key_id,),
        ).fetchone()
        return row is not None

    def _get_last_sequence(self, src_seq_key: str) -> int:
        seq_row = self.conn.execute(
            "SELECT last_sequence_number FROM upis_replay_nonces WHERE source_key = ?",
            (src_seq_key,),
        ).fetchone()
        return int(seq_row["last_sequence_number"]) if seq_row else 0

    def _persist_log(
        self,
        env: UpisEventEnvelope,
        *,
        signature_status: str,
        processing_status: str,
        retry_count: int = 0,
        proposal_id: str = "",
        error_code: str = "",
        error_message: str = "",
        received_at: str,
        processed_at: str | None = None,
    ) -> None:
        with db_transaction(self.conn, immediate=True):
            self.conn.execute(
                """
                INSERT INTO upis_event_log (
                    event_id, idempotency_key, event_type, schema_version, source_module,
                    source_instance, project_id, aggregate_id, sequence_number, correlation_id,
                    causation_id, payload_json, payload_hash, key_id, signature_algorithm,
                    signature_status, processing_status, retry_count, max_retries, proposal_id,
                    error_code, error_message, provenance_json, occurred_at, received_at, processed_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(event_id) DO UPDATE SET
                    signature_status = excluded.signature_status,
                    processing_status = excluded.processing_status,
                    retry_count = excluded.retry_count,
                    proposal_id = CASE WHEN excluded.proposal_id != '' THEN excluded.proposal_id ELSE upis_event_log.proposal_id END,
                    error_code = excluded.error_code,
                    error_message = excluded.error_message,
                    processed_at = excluded.processed_at
                """,
                (
                    env.event_id,
                    env.idempotency_key,
                    env.event_type,
                    env.schema_version,
                    env.source_module,
                    env.source_instance,
                    env.project_id,
                    env.aggregate_id,
                    env.sequence_number,
                    env.correlation_id,
                    env.causation_id,
                    json.dumps(env.payload, sort_keys=True, default=str),
                    env.payload_hash,
                    env.key_id,
                    env.signature_algorithm,
                    signature_status,
                    processing_status,
                    retry_count,
                    self.max_retries,
                    proposal_id,
                    error_code,
                    error_message[:300],
                    json.dumps(
                        ({**env.provenance, "_envelope_signature": env.signature} if env.signature else env.provenance),
                        sort_keys=True,
                        default=str,
                    ),
                    env.occurred_at,
                    received_at,
                    processed_at,
                ),
            )

    def process_event(
        self,
        envelope: UpisEventEnvelope,
        handler: Callable[[UpisEventEnvelope], str] | None = None,
    ) -> EventProcessingResult:
        """
        Execute deterministic verification and idempotent consumption pipeline:
        RECEIVED -> AUTHENTICATED -> VALIDATED -> ACCEPTED -> PROCESSED
        """
        now_dt = datetime.now(UTC)
        received_at = now_dt.isoformat()
        states = ["RECEIVED"]

        existing = self.conn.execute(
            """
            SELECT * FROM upis_event_log
            WHERE event_id = ? OR idempotency_key = ?
            LIMIT 1
            """,
            (envelope.event_id, envelope.idempotency_key),
        ).fetchone()
        retry_count = int(existing["retry_count"]) if existing else 0
        if existing and str(existing["processing_status"]) == "PROCESSED":
            return EventProcessingResult(
                event_id=envelope.event_id,
                event_type=envelope.event_type,
                project_id=envelope.project_id,
                status="DUPLICATE",
                state_history=["RECEIVED", "DUPLICATE"],
                authenticated=True,
                validated=True,
                duplicate=True,
                retry_count=retry_count,
                proposal_id=str(existing["proposal_id"] or ""),
                processed_at=str(existing["processed_at"] or received_at),
            )

        sig_failure = verify_envelope_signature(
            envelope,
            now_dt=now_dt,
            received_at=received_at,
            states=states,
            existing=existing,
            retry_count=retry_count,
            key_provider=self.key_provider,
            max_retries=self.max_retries,
            is_key_revoked_in_db=self._is_key_revoked_in_db,
            persist_log=self._persist_log,
        )
        if sig_failure is not None:
            return sig_failure

        guard_failure = verify_replay_and_schema(
            envelope,
            now_dt=now_dt,
            received_at=received_at,
            states=states,
            max_event_age_seconds=self.max_event_age_seconds,
            authorized_projects=self.authorized_projects,
            get_last_sequence=self._get_last_sequence,
            persist_log=self._persist_log,
        )
        if guard_failure is not None:
            return guard_failure

        self._persist_log(
            envelope,
            signature_status="VALID",
            processing_status="ACCEPTED",
            retry_count=retry_count,
            received_at=received_at,
        )

        src_seq_key = f"{envelope.source_module}:{envelope.source_instance}:{envelope.project_id}"
        try:
            proposal_id = handler(envelope) if handler is not None else ""
            done_at = datetime.now(UTC).isoformat()
            if envelope.sequence_number is not None:
                with db_transaction(self.conn, immediate=True):
                    self.conn.execute(
                        """
                        INSERT INTO upis_replay_nonces (source_key, last_sequence_number, updated_at)
                        VALUES (?, ?, ?)
                        ON CONFLICT(source_key) DO UPDATE SET
                            last_sequence_number = excluded.last_sequence_number,
                            updated_at = excluded.updated_at
                        """,
                        (src_seq_key, envelope.sequence_number, done_at),
                    )
            self._persist_log(
                envelope,
                signature_status="VALID",
                processing_status="PROCESSED",
                retry_count=retry_count,
                proposal_id=proposal_id,
                received_at=received_at,
                processed_at=done_at,
            )
            return EventProcessingResult(
                event_id=envelope.event_id,
                event_type=envelope.event_type,
                project_id=envelope.project_id,
                status="PROCESSED",
                state_history=[*states, "PROCESSED"],
                authenticated=True,
                validated=True,
                retry_count=retry_count,
                proposal_id=proposal_id,
                processed_at=done_at,
            )
        except Exception as exc:
            next_retry = retry_count + 1
            retryable = next_retry < self.max_retries
            term_status = "RETRY_PENDING" if retryable else "PROCESSING_FAILED"
            self._persist_log(
                envelope,
                signature_status="VALID",
                processing_status=term_status,
                retry_count=next_retry,
                error_code="HANDLER_ERROR",
                error_message=str(exc),
                received_at=received_at,
            )
            return EventProcessingResult(
                event_id=envelope.event_id,
                event_type=envelope.event_type,
                project_id=envelope.project_id,
                status=term_status,
                state_history=[*states, term_status],
                authenticated=True,
                validated=True,
                retry_count=next_retry,
                retryable=retryable,
                error_code="HANDLER_ERROR",
                error_message=str(exc)[:300],
            )

    def inspect_event_log(
        self,
        *,
        statuses: tuple[str, ...] | None = None,
        project_id: str | None = None,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        """Inspect UPIS event log entries cleanly without exposing any secret key material."""
        where: list[str] = []
        params: list[Any] = []
        if project_id is not None:
            where.append("project_id = ?")
            params.append(project_id)
        if statuses:
            placeholders = ", ".join("?" for _ in statuses)
            where.append(f"processing_status IN ({placeholders})")
            params.extend(statuses)
        clause = ("WHERE " + " AND ".join(where)) if where else ""
        sql = f"""
            SELECT event_id, idempotency_key, event_type, schema_version, source_module,
                   source_instance, project_id, aggregate_id, sequence_number, key_id,
                   signature_algorithm, signature_status, processing_status,
                   retry_count, max_retries, proposal_id, error_code, error_message,
                   occurred_at, received_at, processed_at
            FROM upis_event_log
            {clause}
            ORDER BY received_at ASC, event_id ASC
            LIMIT ?
        """
        params.append(max(1, min(limit, 500)))
        rows = self.conn.execute(sql, tuple(params)).fetchall()
        now_dt = datetime.now(UTC)
        out: list[dict[str, Any]] = []
        for r in rows:
            item = dict(r)
            try:
                rec_dt = datetime.fromisoformat(str(item["received_at"]))
                if rec_dt.tzinfo is None:
                    rec_dt = rec_dt.replace(tzinfo=UTC)
                item["age_seconds"] = max(0.0, round((now_dt - rec_dt).total_seconds(), 2))
            except ValueError:
                item["age_seconds"] = 0.0
            out.append(item)
        return out

    def inspect_failed_events(
        self,
        *,
        project_id: str | None = None,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        """List failed, rejected, or retry-pending events for operational dead-letter inspection."""
        return self.inspect_event_log(
            statuses=(
                "RETRY_PENDING",
                "PROCESSING_FAILED",
                "INVALID_SIGNATURE",
                "INVALID_SCHEMA",
                "UNAUTHORIZED_PROJECT",
                "REJECTED",
            ),
            project_id=project_id,
            limit=limit,
        )

    def dead_letter_stats(self, *, project_id: str | None = None) -> dict[str, Any]:
        """Summarize failed/pending event counts and oldest pending event age."""
        where = "WHERE project_id = ?" if project_id is not None else ""
        params: tuple[Any, ...] = (project_id,) if project_id is not None else ()
        rows = self.conn.execute(
            f"SELECT processing_status, count(*) AS cnt FROM upis_event_log {where} GROUP BY processing_status",
            params,
        ).fetchall()
        counts = {str(r["processing_status"]): int(r["cnt"]) for r in rows}
        pending_where = "processing_status IN ('RECEIVED','ACCEPTED','RETRY_PENDING')"
        if project_id is not None:
            pending_where += " AND project_id = ?"
        oldest_row = self.conn.execute(
            f"SELECT min(received_at) AS oldest_ts FROM upis_event_log WHERE {pending_where}",
            params,
        ).fetchone()
        oldest_age = 0.0
        oldest_ts = str(oldest_row["oldest_ts"]) if oldest_row and oldest_row["oldest_ts"] else ""
        if oldest_ts:
            try:
                dt = datetime.fromisoformat(oldest_ts)
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=UTC)
                oldest_age = max(0.0, round((datetime.now(UTC) - dt).total_seconds(), 2))
            except ValueError:
                oldest_age = 0.0
        dead_letter_total = sum(
            counts.get(k, 0)
            for k in ("PROCESSING_FAILED", "INVALID_SIGNATURE", "INVALID_SCHEMA", "UNAUTHORIZED_PROJECT", "REJECTED")
        )
        return {
            "counts_by_status": counts,
            "retry_pending": counts.get("RETRY_PENDING", 0),
            "processing_failed": counts.get("PROCESSING_FAILED", 0),
            "dead_letter_total": dead_letter_total,
            "processed_total": counts.get("PROCESSED", 0),
            "oldest_pending_received_at": oldest_ts,
            "oldest_pending_age_seconds": oldest_age,
        }

    def safe_replay_event(
        self,
        event_id: str,
        *,
        envelope: UpisEventEnvelope | None = None,
        handler: Callable[[UpisEventEnvelope], str] | None = None,
    ) -> EventProcessingResult:
        """
        Safely replay an event currently in RETRY_PENDING or PROCESSING_FAILED.
        Always re-executes full cryptographic authentication, key lifecycle,
        schema validation, and idempotency checks (never bypasses security gates).
        """
        row = self.conn.execute(
            "SELECT * FROM upis_event_log WHERE event_id = ?",
            (event_id,),
        ).fetchone()
        if not row:
            raise KeyError(f"Event '{event_id}' not found in upis_event_log.")
        cur_status = str(row["processing_status"])
        if cur_status not in ("RETRY_PENDING", "PROCESSING_FAILED"):
            raise PermissionError(
                f"Safe replay refused for event '{event_id}' with processing_status='{cur_status}'."
            )
        if envelope is not None:
            if envelope.event_id != event_id:
                raise ValueError(f"Supplied envelope event_id='{envelope.event_id}' does not match '{event_id}'.")
            replay_env = envelope
        else:
            prov = json.loads(row["provenance_json"] or "{}")
            stored_sig = str(prov.pop("_envelope_signature", ""))
            replay_env = UpisEventEnvelope(
                event_id=str(row["event_id"]),
                event_type=str(row["event_type"]),
                schema_version=str(row["schema_version"]),
                source_module=str(row["source_module"]),
                source_instance=str(row["source_instance"]),
                project_id=str(row["project_id"]),
                aggregate_id=str(row["aggregate_id"]),
                occurred_at=str(row["occurred_at"]),
                emitted_at=str(row["received_at"]),
                sequence_number=row["sequence_number"],
                correlation_id=str(row["correlation_id"]),
                causation_id=str(row["causation_id"]),
                idempotency_key=str(row["idempotency_key"]),
                payload=json.loads(row["payload_json"] or "{}"),
                payload_hash=str(row["payload_hash"]),
                key_id=str(row["key_id"]),
                signature_algorithm=str(row["signature_algorithm"]),
                signature=stored_sig,
                provenance=prov,
            )
        return self.process_event(replay_env, handler=handler)
