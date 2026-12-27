"""Crash Recovery, Quarantine, Rollback & Env Sync Mixin for DurablePromotionEngine."""

from __future__ import annotations

import logging
import uuid
from pathlib import Path
from typing import Any, Callable, List, Optional

from uniskill.learning_lifecycle import LearningLifecycleError, LearningProposalStatus
from uniskill.promotion_models import (
    EnvSyncStatusRecord,
    PromotionRecoveryResult,
    PromotionResult,
    PromotionTransactionState,
    SyncStatus,
    _atomic_write_bytes,
    _get_skill_lock,
    _sha256_bytes,
    _sha256_file,
    _utc_iso,
)

logger = logging.getLogger(__name__)


class _PromotionRecoveryMixin:
    """Recovery, rollback, and environment sync status methods."""

    def reconcile_incomplete_promotions(
        self,
        *,
        skill_id: Optional[str] = None,
        crash_hook: Optional[Callable[[str, str], None]] = None,
        governance_verifier: Optional[Any] = None,
    ) -> PromotionRecoveryResult:
        """Deterministic startup/pre-promotion crash recovery across all non-terminal journal rows."""
        from uniskill.governance_port import verify_governance_decision as verify_governance_decision_in_db

        terminal = (
            PromotionTransactionState.DB_COMMITTED.value,
            PromotionTransactionState.RECOVERED_COMPLETED.value,
            PromotionTransactionState.RECOVERED_ROLLED_BACK.value,
            PromotionTransactionState.ABORTED.value,
        )
        conn = self._connect()
        try:
            if skill_id:
                rows = conn.execute(
                    "SELECT * FROM skill_promotion_journal WHERE skill_id = ? AND transaction_state NOT IN (?, ?, ?, ?)",
                    (skill_id, *terminal),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM skill_promotion_journal WHERE transaction_state NOT IN (?, ?, ?, ?)",
                    terminal,
                ).fetchall()
        finally:
            conn.close()

        res = PromotionRecoveryResult()
        for row in rows:
            tx_id = str(row["promotion_transaction_id"])
            s_id = str(row["skill_id"])
            prop_id = str(row["proposal_id"])
            target = Path(str(row["canonical_target"]))
            snap = Path(str(row["snapshot_path"]))
            baseline_digest = str(row["baseline_digest"])
            candidate_digest = str(row["candidate_digest"])

            if crash_hook:
                crash_hook("DURING_RECOVERY", tx_id)

            actual_digest = _sha256_file(target) or _sha256_bytes(b"")
            snap_digest = _sha256_file(snap)
            snap_ok = snap.is_file() and snap_digest == baseline_digest

            prop = self.ledger.get_proposal(prop_id)
            bindings = self.ledger.list_verification_bindings(prop_id) if prop else []
            latest_b = bindings[-1] if bindings else None

            op_id = f"skill.promote:{s_id}@{prop.target_version}" if prop else ""
            gov_scope = (
                {
                    "proposal_id": prop.proposal_id,
                    "skill_id": s_id,
                    "target_version": prop.target_version,
                    "candidate_digest": prop.candidate_digest,
                    "verification_id": str(row["verification_id"]),
                }
                if prop
                else {}
            )
            gov_ok, _, _ = (
                verify_governance_decision_in_db(
                    self.db_path,
                    decision_id=str(row["governance_decision_id"]),
                    verifier=governance_verifier or getattr(self, "_governance_verifier", None),
                    operation_id=op_id,
                    expected_scope=gov_scope,
                    require_human_approval=False,
                )
                if prop
                else (False, "NO_PROPOSAL", {})
            )

            can_complete = (
                actual_digest == candidate_digest
                and snap_ok
                and prop is not None
                and prop.candidate_digest == candidate_digest
                and latest_b is not None
                and latest_b.verdict == "VERIFIED"
                and latest_b.verification_id == str(row["verification_id"])
                and latest_b.verification_bundle_digest == str(row["verification_bundle_digest"])
                and gov_ok
            )

            if can_complete and prop is not None:
                c = self._connect()
                try:
                    c.execute("BEGIN IMMEDIATE")
                    existing_v = c.execute(
                        "SELECT version_record_id FROM skill_version_history WHERE skill_id = ? AND version = ?",
                        (s_id, prop.target_version),
                    ).fetchone()
                    if existing_v is None:
                        c.execute("UPDATE skill_version_history SET is_active = 0 WHERE skill_id = ?", (s_id,))
                        c.execute(
                            """
                            INSERT INTO skill_version_history (
                                version_record_id, skill_id, version, proposal_id, promotion_transaction_id,
                                candidate_digest, baseline_version, baseline_digest,
                                verification_id, verification_bundle_digest, governance_decision_id,
                                snapshot_path, promoted_at, is_active
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
                            """,
                            (
                                f"ver-{uuid.uuid4().hex[:14]}",
                                s_id,
                                prop.target_version,
                                prop.proposal_id,
                                tx_id,
                                candidate_digest,
                                str(row["baseline_version"]),
                                baseline_digest,
                                str(row["verification_id"]),
                                str(row["verification_bundle_digest"]),
                                str(row["governance_decision_id"]),
                                str(snap),
                                _utc_iso(),
                            ),
                        )
                    c.execute(
                        "UPDATE skill_learning_proposals SET status = ?, updated_at = ? WHERE proposal_id = ?",
                        (LearningProposalStatus.PROMOTED.value, _utc_iso(), prop.proposal_id),
                    )
                    c.execute(
                        """
                        UPDATE skill_promotion_journal
                        SET transaction_state = ?, filesystem_operation_status = 'REPLACED',
                            database_commit_status = 'COMMITTED',
                            recovery_attempt_count = recovery_attempt_count + 1,
                            last_recovery_timestamp = ?
                        WHERE promotion_transaction_id = ?
                        """,
                        (PromotionTransactionState.RECOVERED_COMPLETED.value, _utc_iso(), tx_id),
                    )
                    self._write_audit(c, tx_id, "PROMOTION_RECOVERED_COMPLETED", True, {"skill_id": s_id})
                    c.execute("COMMIT")
                    res.completed_tx_ids.append(tx_id)
                    res.recovered_count += 1
                except Exception:
                    if c.in_transaction:
                        c.execute("ROLLBACK")
                    raise
                finally:
                    c.close()
            else:
                # ROLLBACK RECOVERY or QUARANTINE
                if snap_ok:
                    _atomic_write_bytes(target, snap.read_bytes())
                    restored_ok = _sha256_file(target) == baseline_digest
                else:
                    restored_ok = False

                c = self._connect()
                try:
                    c.execute("BEGIN IMMEDIATE")
                    if restored_ok:
                        c.execute(
                            """
                            UPDATE skill_promotion_journal
                            SET transaction_state = ?, filesystem_operation_status = 'REVERTED',
                                database_commit_status = 'ROLLED_BACK',
                                recovery_attempt_count = recovery_attempt_count + 1,
                                last_recovery_timestamp = ?,
                                error_code = 'RECOVERY_ROLLED_BACK'
                            WHERE promotion_transaction_id = ?
                            """,
                            (PromotionTransactionState.RECOVERED_ROLLED_BACK.value, _utc_iso(), tx_id),
                        )
                        self._write_audit(c, tx_id, "PROMOTION_RECOVERED_ROLLED_BACK", True, {"skill_id": s_id})
                        res.rolled_back_tx_ids.append(tx_id)
                        res.recovered_count += 1
                    else:
                        c.execute(
                            """
                            INSERT OR REPLACE INTO skill_quarantine_state (
                                skill_id, status, reason, promotion_transaction_id, quarantined_at
                            ) VALUES (?, 'PROMOTION_INCONSISTENT', ?, ?, ?)
                            """,
                            (s_id, "Baseline snapshot missing or corrupt during crash recovery.", tx_id, _utc_iso()),
                        )
                        c.execute(
                            """
                            UPDATE skill_promotion_journal
                            SET transaction_state = ?, filesystem_operation_status = 'FAILED',
                                database_commit_status = 'ROLLED_BACK',
                                recovery_attempt_count = recovery_attempt_count + 1,
                                last_recovery_timestamp = ?,
                                error_code = 'PROMOTION_INCONSISTENT'
                            WHERE promotion_transaction_id = ?
                            """,
                            (PromotionTransactionState.ABORTED.value, _utc_iso(), tx_id),
                        )
                        self._write_audit(c, tx_id, "PROMOTION_INCONSISTENT_QUARANTINE", False, {"skill_id": s_id})
                        res.quarantined_skills.append(s_id)
                    c.execute("COMMIT")
                except Exception:
                    if c.in_transaction:
                        c.execute("ROLLBACK")
                    raise
                finally:
                    c.close()

        return res

    def rollback_version(self, *, skill_id: str, target_version: str, actor_id: str = "operator") -> PromotionResult:
        """Disk-backed rollback restoring a verified historical snapshot while preserving all history."""
        with _get_skill_lock(skill_id):
            conn = self._connect()
            try:
                row = conn.execute(
                    "SELECT * FROM skill_version_history WHERE skill_id = ? AND version = ?",
                    (skill_id, target_version),
                ).fetchone()
            finally:
                conn.close()

            if row is None:
                raise LearningLifecycleError(f"Unknown version '{target_version}' for skill '{skill_id}'.")

            snap = Path(str(row["snapshot_path"]))
            expected_digest = str(row["baseline_digest"])
            target_file = self.canonical_lessons_path(skill_id)
            if not snap.is_file() or _sha256_file(snap) != expected_digest:
                raise LearningLifecycleError(
                    f"CORRUPT_OR_MISSING_SNAPSHOT: Cannot rollback '{skill_id}' to '{target_version}'."
                )

            _atomic_write_bytes(target_file, snap.read_bytes())
            if _sha256_file(target_file) != expected_digest:
                raise LearningLifecycleError("ROLLBACK_POST_WRITE_DIGEST_MISMATCH")

            c = self._connect()
            try:
                c.execute("BEGIN IMMEDIATE")
                c.execute(
                    "UPDATE skill_version_history SET is_active = 0, rolled_back_at = ? WHERE skill_id = ? AND is_active = 1",
                    (_utc_iso(), skill_id),
                )
                c.execute(
                    "UPDATE skill_learning_proposals SET status = ?, updated_at = ? WHERE proposal_id = ?",
                    (LearningProposalStatus.ROLLED_BACK.value, _utc_iso(), str(row["proposal_id"])),
                )
                self._write_audit(
                    c,
                    str(row["proposal_id"]),
                    "SKILL_ROLLED_BACK",
                    True,
                    {"skill_id": skill_id, "restored_baseline": target_version, "actor": actor_id},
                )
                c.execute("COMMIT")
            except Exception:
                if c.in_transaction:
                    c.execute("ROLLBACK")
                raise
            finally:
                c.close()

            return PromotionResult(
                promoted=True,
                proposal_id=str(row["proposal_id"]),
                skill_id=skill_id,
                active_version=str(row["baseline_version"]),
                previous_version=target_version,
                status=LearningProposalStatus.ROLLED_BACK,
                canonical_digest=expected_digest,
                reason=f"Rolled back '{skill_id}' from '{target_version}' to '{row['baseline_version']}'.",
            )

    def record_env_sync_status(
        self,
        *,
        skill_id: str,
        canonical_version: str,
        environment_name: str,
        target_digest: str,
        sync_status: SyncStatus,
        error_summary: Optional[str] = None,
    ) -> EnvSyncStatusRecord:
        """Track cross-environment sync separately from canonical PROMOTED status."""
        sync_id = f"sync-{uuid.uuid4().hex[:12]}"
        now_iso = _utc_iso()
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            conn.execute(
                """
                INSERT INTO skill_env_sync_status (
                    sync_id, skill_id, canonical_version, environment_name,
                    target_digest, sync_status, error_summary, attempt_count, last_attempt_timestamp
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?)
                """,
                (sync_id, skill_id, canonical_version, environment_name, target_digest, sync_status.value, error_summary, now_iso),
            )
            conn.execute("COMMIT")
            return EnvSyncStatusRecord(
                sync_id=sync_id,
                skill_id=skill_id,
                canonical_version=canonical_version,
                environment_name=environment_name,
                target_digest=target_digest,
                sync_status=sync_status,
                error_summary=error_summary,
                attempt_count=1,
                last_attempt_timestamp=now_iso,
            )
        except Exception:
            if conn.in_transaction:
                conn.execute("ROLLBACK")
            raise
        finally:
            conn.close()

    def list_env_sync_status(self, skill_id: str) -> List[EnvSyncStatusRecord]:
        conn = self._connect()
        try:
            rows = conn.execute(
                "SELECT * FROM skill_env_sync_status WHERE skill_id = ? ORDER BY last_attempt_timestamp ASC",
                (skill_id,),
            ).fetchall()
            return [EnvSyncStatusRecord(**dict(r)) for r in rows]
        finally:
            conn.close()
