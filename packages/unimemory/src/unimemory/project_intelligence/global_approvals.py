"""Governance approval & provenance verification mixin for GlobalIntelligenceLayer."""

from __future__ import annotations

import hashlib
import secrets
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from unimemory.project_intelligence.global_provenance import (
    PERMITTED_GLOBAL_CATEGORIES,
    GlobalGovernanceError,
    aggregate_approval_operation_id,
    aggregate_approval_scope,
    aggregate_source_revision_from_connection,
    contribution_content_digest_from_row,
    load_unigov_approval_scope,
    verify_active_source_provenance,
    verify_unigov_approval_record,
)

__all__ = [
    "GlobalApprovalsMixin",
    "GlobalGovernanceError",
    "PERMITTED_GLOBAL_CATEGORIES",
]


class GlobalApprovalsMixin:
    @staticmethod
    def _aggregate_source_revision_from_connection(conn: sqlite3.Connection) -> str:
        return aggregate_source_revision_from_connection(conn)

    def get_aggregate_source_revision(self) -> str:
        """Return a deterministic digest of current aggregate content and sharing consent."""
        with self._connect() as conn:
            return self._aggregate_source_revision_from_connection(conn)

    @staticmethod
    def aggregate_approval_scope(
        aggregate_id: str,
        source_revision: str,
        *,
        decision: str = "APPROVE",
        approval_reference: str = "",
    ) -> dict[str, str]:
        return aggregate_approval_scope(
            aggregate_id,
            source_revision,
            decision=decision,
            approval_reference=approval_reference,
        )

    @staticmethod
    def aggregate_approval_operation_id(scope: dict[str, str], *, operation_type: str) -> str:
        return aggregate_approval_operation_id(scope, operation_type=operation_type)

    @staticmethod
    def _verify_unigov_approval_record(
        governance_db_path: Path | str,
        *,
        approval_request_id: str,
        operation_id: str,
        operation_type: str,
        scope: dict[str, str],
        now: datetime | None = None,
    ) -> dict[str, str]:
        """Verify persisted provenance produced by UniGov's cryptographic decision pipeline."""
        return verify_unigov_approval_record(
            governance_db_path,
            approval_request_id=approval_request_id,
            operation_id=operation_id,
            operation_type=operation_type,
            scope=scope,
            now=now,
        )

    def _load_unigov_approval_scope(
        self, governance_db_path: Path | str, approval_request_id: str
    ) -> tuple[sqlite3.Row, dict[str, Any]]:
        return load_unigov_approval_scope(governance_db_path, approval_request_id)

    @staticmethod
    def _contribution_content_digest_from_row(row: sqlite3.Row) -> str:
        return contribution_content_digest_from_row(row)

    def _verify_active_source_provenance(self, governance_db_path: Path | str) -> bool:
        """Verify every currently admitted consent and indexed contribution against live UniGov state."""
        return verify_active_source_provenance(
            self._connect,
            self._contributor_digest,
            governance_db_path,
        )

    def approve_aggregate_projection(
        self,
        *,
        aggregate_id: str,
        expected_source_revision: str,
        governance_db_path: Path | str,
        approval_request_id: str,
    ) -> str:
        """Record an aggregate approval only after UniGov's verified human decision exists."""
        if self.read_only:
            raise GlobalGovernanceError("Cannot issue aggregate approvals from a read-only GlobalIntelligenceLayer")
        scope = self.aggregate_approval_scope(aggregate_id, expected_source_revision)
        operation_id = self.aggregate_approval_operation_id(
            scope, operation_type="GLOBAL_AGGREGATE_PROJECTION"
        )
        if not self._verify_active_source_provenance(governance_db_path):
            raise GlobalGovernanceError("Source consent or contribution approval provenance is not valid")
        provenance = self._verify_unigov_approval_record(
            governance_db_path,
            approval_request_id=approval_request_id,
            operation_id=operation_id,
            operation_type="GLOBAL_AGGREGATE_PROJECTION",
            scope=scope,
        )
        current_revision = self.get_aggregate_source_revision()
        if current_revision != expected_source_revision:
            raise GlobalGovernanceError("Aggregate source revision changed; refresh before recording approval")
        actor_role = provenance["actor_role"]
        actor_type = "founder" if actor_role == "founder" else (
            "human" if actor_role == "human-operator" else "governor"
        )
        approval_reference = f"gapp-{hashlib.sha256(approval_request_id.encode()).hexdigest()[:24]}"
        rationale = f"UniGov verified approval {approval_request_id}"
        now = datetime.now(UTC).isoformat()
        with self._connect() as conn:
            current_in_tx = self._aggregate_source_revision_from_connection(conn)
            if current_in_tx != expected_source_revision:
                raise GlobalGovernanceError("Aggregate source revision changed during approval write")
            existing = conn.execute(
                "SELECT approval_reference FROM global_aggregate_approvals WHERE governance_approval_request_id = ?",
                (approval_request_id,),
            ).fetchone()
            if existing:
                return str(existing["approval_reference"])
            conn.execute(
                """
                INSERT INTO global_aggregate_approvals (
                    approval_reference, aggregate_id, source_revision, decision,
                    actor_id, actor_type, rationale, approved_at, revoked_at,
                    governance_approval_request_id, governance_operation_id, credential_sha256, key_id
                ) VALUES (?, ?, ?, 'APPROVED', ?, ?, ?, ?, '', ?, ?, ?, ?)
                """,
                (
                    approval_reference, aggregate_id.strip(), current_in_tx, provenance["actor_id"],
                    actor_type, rationale, now, approval_request_id, operation_id,
                    provenance["credential_sha256"], provenance["key_id"],
                ),
            )
            conn.execute(
                """
                INSERT INTO global_aggregate_approval_events (
                    event_id, approval_reference, aggregate_id, event_type,
                    actor_id, actor_type, rationale, created_at,
                    governance_approval_request_id, credential_sha256
                ) VALUES (?, ?, ?, 'APPROVED', ?, ?, ?, ?, ?, ?)
                """,
                (
                    f"gaevt-{secrets.token_hex(12)}", approval_reference, aggregate_id.strip(),
                    provenance["actor_id"], actor_type, rationale, now, approval_request_id,
                    provenance["credential_sha256"],
                ),
            )
            conn.commit()
        return approval_reference

    def revoke_aggregate_projection_approval(
        self,
        *,
        approval_reference: str,
        governance_db_path: Path | str,
        revocation_request_id: str,
    ) -> None:
        """Revoke only after a separately authenticated UniGov revocation decision."""
        if self.read_only:
            raise GlobalGovernanceError("Cannot revoke aggregate approvals from a read-only GlobalIntelligenceLayer")
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM global_aggregate_approvals WHERE approval_reference = ?",
                (approval_reference,),
            ).fetchone()
        if not row:
            raise KeyError(f"Aggregate approval '{approval_reference}' not found")
        if str(row["decision"]) == "REVOKED":
            return
        scope = self.aggregate_approval_scope(
            str(row["aggregate_id"]),
            str(row["source_revision"]),
            decision="REVOKE",
            approval_reference=approval_reference,
        )
        operation_id = self.aggregate_approval_operation_id(
            scope, operation_type="GLOBAL_AGGREGATE_PROJECTION_REVOKE"
        )
        provenance = self._verify_unigov_approval_record(
            governance_db_path,
            approval_request_id=revocation_request_id,
            operation_id=operation_id,
            operation_type="GLOBAL_AGGREGATE_PROJECTION_REVOKE",
            scope=scope,
        )
        now = datetime.now(UTC).isoformat()
        actor_role = provenance["actor_role"]
        actor_type = "founder" if actor_role == "founder" else (
            "human" if actor_role == "human-operator" else "governor"
        )
        rationale = f"UniGov verified revocation {revocation_request_id}"
        with self._connect() as conn:
            current = conn.execute(
                "SELECT decision FROM global_aggregate_approvals WHERE approval_reference = ?",
                (approval_reference,),
            ).fetchone()
            if not current or str(current["decision"]) == "REVOKED":
                return
            conn.execute(
                "UPDATE global_aggregate_approvals SET decision='REVOKED', revoked_at=? WHERE approval_reference=?",
                (now, approval_reference),
            )
            conn.execute(
                """
                INSERT INTO global_aggregate_approval_events (
                    event_id, approval_reference, aggregate_id, event_type,
                    actor_id, actor_type, rationale, created_at,
                    governance_approval_request_id, credential_sha256
                ) VALUES (?, ?, ?, 'REVOKED', ?, ?, ?, ?, ?, ?)
                """,
                (
                    f"gaevt-{secrets.token_hex(12)}", approval_reference, str(row["aggregate_id"]),
                    provenance["actor_id"], actor_type, rationale, now, revocation_request_id,
                    provenance["credential_sha256"],
                ),
            )
            conn.commit()

    def verify_aggregate_projection_approval(
        self,
        *,
        aggregate_id: str,
        approval_reference: str,
        source_revision: str,
        governance_db_path: Path | str,
    ) -> bool:
        """Verify live aggregate revision and its linked, verified UniGov human approval."""
        if not self.read_only:
            raise GlobalGovernanceError("Aggregate projection verification requires a read-only GlobalIntelligenceLayer")
        if not aggregate_id.strip() or not approval_reference.strip() or not source_revision.strip():
            return False
        try:
            with self._connect() as conn:
                current_revision = self._aggregate_source_revision_from_connection(conn)
                if current_revision != source_revision:
                    return False
                row = conn.execute(
                    "SELECT * FROM global_aggregate_approvals WHERE approval_reference = ?",
                    (approval_reference,),
                ).fetchone()
        except sqlite3.Error:
            return False
        if not row:
            return False
        required_columns = {
            "governance_approval_request_id", "governance_operation_id",
            "credential_sha256", "key_id", "actor_id",
        }
        if not required_columns.issubset(row.keys()):
            return False
        if (
            str(row["aggregate_id"]) != aggregate_id
            or str(row["source_revision"]) != source_revision
            or str(row["decision"]) != "APPROVED"
            or not str(row["governance_approval_request_id"] or "")
        ):
            return False
        scope = self.aggregate_approval_scope(aggregate_id, source_revision)
        operation_id = self.aggregate_approval_operation_id(
            scope, operation_type="GLOBAL_AGGREGATE_PROJECTION"
        )
        try:
            provenance = self._verify_unigov_approval_record(
                governance_db_path,
                approval_request_id=str(row["governance_approval_request_id"]),
                operation_id=operation_id,
                operation_type="GLOBAL_AGGREGATE_PROJECTION",
                scope=scope,
            )
        except (GlobalGovernanceError, OSError, ValueError):
            return False
        return bool(
            str(row["governance_operation_id"]) == operation_id
            and str(row["credential_sha256"]) == provenance["credential_sha256"]
            and str(row["key_id"]) == provenance["key_id"]
            and str(row["actor_id"]) == provenance["actor_id"]
            and self._verify_active_source_provenance(governance_db_path)
        )
