"""Governed 20-step Durable Promotion Transaction Mixin."""

from __future__ import annotations

import logging
import uuid
from typing import Any, Callable, Optional

from uniskill.learning_lifecycle import (
    LearningClassification,
    LearningProposalStatus,
    VerificationEvidenceBinding,
)
from uniskill.promotion_models import (
    PROMOTION_SCHEMA_VERSION,
    PromotionResult,
    PromotionTransactionState,
    _atomic_write_bytes,
    _get_skill_lock,
    _sha256_bytes,
    _sha256_file,
    _utc_iso,
)

logger = logging.getLogger(__name__)


class _PromotionTxMixin:
    """Transactional promotion workflow for DurablePromotionEngine."""

    def promote_proposal(
        self,
        *,
        proposal_id: str,
        verification_bundle: Any,
        governance_decision_id: str,
        require_human_approval: bool = True,
        allow_security_sensitive_review: bool = False,
        crash_hook: Optional[Callable[[str, str], None]] = None,
        governance_verifier: Optional[Any] = None,
    ) -> PromotionResult:
        """Execute the 20-step governed promotion sequence with durable journal & TOCTOU recheck."""
        from uniskill.governance_port import verify_governance_decision as verify_governance_decision_in_db
        from univerify.artifact_verifier import ArtifactVerificationVerdict, recheck_artifact_bundle

        prop = self.ledger.get_proposal(proposal_id)
        if prop is None:
            return PromotionResult(
                promoted=False,
                proposal_id=proposal_id,
                skill_id="unknown",
                active_version="unknown",
                status=LearningProposalStatus.REJECTED,
                error_code="PROPOSAL_NOT_FOUND",
                reason=f"Proposal '{proposal_id}' not found.",
            )

        with _get_skill_lock(prop.skill_id):
            # Reconcile any interrupted promotions on this skill first
            self.reconcile_incomplete_promotions(skill_id=prop.skill_id)

            q_reason = self.is_skill_quarantined(prop.skill_id)
            if q_reason:
                return PromotionResult(
                    promoted=False,
                    proposal_id=prop.proposal_id,
                    skill_id=prop.skill_id,
                    active_version=prop.baseline_version,
                    status=prop.status,
                    error_code="PROMOTION_INCONSISTENT",
                    reason=f"Skill '{prop.skill_id}' is quarantined: {q_reason}",
                )

            # Idempotency: already PROMOTED -> return existing record without duplicate version
            if prop.status == LearningProposalStatus.PROMOTED:
                active = self.get_active_version(prop.skill_id)
                return PromotionResult(
                    promoted=True,
                    idempotent_replay=True,
                    promotion_transaction_id=active.promotion_transaction_id if active else None,
                    proposal_id=prop.proposal_id,
                    skill_id=prop.skill_id,
                    active_version=active.version if active else prop.target_version,
                    previous_version=prop.baseline_version,
                    status=LearningProposalStatus.PROMOTED,
                    canonical_digest=active.candidate_digest if active else prop.candidate_digest,
                    reason="Idempotent replay: proposal already PROMOTED.",
                )

            # Classification & state guards
            if prop.classification in (LearningClassification.DUPLICATE, LearningClassification.CONFLICTING):
                return PromotionResult(
                    promoted=False,
                    proposal_id=prop.proposal_id,
                    skill_id=prop.skill_id,
                    active_version=prop.baseline_version,
                    status=prop.status,
                    error_code=f"BLOCKED_{prop.classification.value}",
                    reason=f"Cannot promote {prop.classification.value} proposal.",
                )
            if prop.classification == LearningClassification.SECURITY_SENSITIVE and not allow_security_sensitive_review:
                return PromotionResult(
                    promoted=False,
                    proposal_id=prop.proposal_id,
                    skill_id=prop.skill_id,
                    active_version=prop.baseline_version,
                    status=prop.status,
                    error_code="SECURITY_SENSITIVE_REVIEW_REQUIRED",
                    reason="SECURITY_SENSITIVE proposal blocked without explicit review.",
                )
            if prop.status == LearningProposalStatus.REJECTED:
                return PromotionResult(
                    promoted=False,
                    proposal_id=prop.proposal_id,
                    skill_id=prop.skill_id,
                    active_version=prop.baseline_version,
                    status=prop.status,
                    error_code="PROPOSAL_REJECTED",
                    reason="Cannot promote REJECTED proposal.",
                )

            # Phase B verification binding check
            bindings = self.ledger.list_verification_bindings(prop.proposal_id)
            if not bindings:
                return PromotionResult(
                    promoted=False,
                    proposal_id=prop.proposal_id,
                    skill_id=prop.skill_id,
                    active_version=prop.baseline_version,
                    status=prop.status,
                    error_code="MISSING_VERIFICATION_BINDING",
                    reason="No Phase B verification binding recorded in .unigov/state.db.",
                )
            latest_binding: VerificationEvidenceBinding = bindings[-1]
            if latest_binding.verdict != "VERIFIED" or latest_binding.candidate_digest != prop.candidate_digest:
                return PromotionResult(
                    promoted=False,
                    proposal_id=prop.proposal_id,
                    skill_id=prop.skill_id,
                    active_version=prop.baseline_version,
                    status=prop.status,
                    error_code="INVALID_VERIFICATION_BINDING",
                    reason="Verification binding is not VERIFIED or candidate_digest mismatches.",
                )

            if verification_bundle is None or verification_bundle.verdict != ArtifactVerificationVerdict.VERIFIED:
                return PromotionResult(
                    promoted=False,
                    proposal_id=prop.proposal_id,
                    skill_id=prop.skill_id,
                    active_version=prop.baseline_version,
                    status=prop.status,
                    error_code="VERIFICATION_BUNDLE_INVALID",
                    reason="Authoritative ArtifactVerificationBundle is missing or not VERIFIED.",
                )

            # Immutable 5-tuple binding check
            if (
                verification_bundle.verification_id != latest_binding.verification_id
                or verification_bundle.bundle_digest != latest_binding.verification_bundle_digest
                or verification_bundle.workspace_id != latest_binding.workspace_identity
            ):
                return PromotionResult(
                    promoted=False,
                    proposal_id=prop.proposal_id,
                    skill_id=prop.skill_id,
                    active_version=prop.baseline_version,
                    status=prop.status,
                    error_code="EVIDENCE_BINDING_MISMATCH",
                    reason="Verification bundle does not match Phase B DB binding.",
                )

            # Fail-closed Human Authentication Gate (Section 2.1):
            # Human-gated promotions MUST remain AUTHORIZATION_PENDING until an authenticated principal mechanism exists.
            if require_human_approval:
                return PromotionResult(
                    promoted=False,
                    proposal_id=prop.proposal_id,
                    skill_id=prop.skill_id,
                    active_version=prop.baseline_version,
                    status=LearningProposalStatus.AUTHORIZATION_PENDING,
                    error_code="AUTHORIZATION_PENDING",
                    reason=(
                        "Human-gated promotion remains AUTHORIZATION_PENDING: "
                        "authenticated human principal mechanism not established."
                    ),
                )

            # Authoritative UniGov DB cross-check for non-human-gated policy decision
            op_id = f"skill.promote:{prop.skill_id}@{prop.target_version}"
            gov_scope = {
                "proposal_id": prop.proposal_id,
                "skill_id": prop.skill_id,
                "target_version": prop.target_version,
                "candidate_digest": prop.candidate_digest,
                "verification_id": latest_binding.verification_id,
            }
            gov_ok, gov_reason, _ = verify_governance_decision_in_db(
                self.db_path,
                decision_id=governance_decision_id,
                verifier=governance_verifier or getattr(self, "_governance_verifier", None),
                operation_id=op_id,
                expected_scope=gov_scope,
                require_human_approval=False,
            )
            if not gov_ok:
                return PromotionResult(
                    promoted=False,
                    proposal_id=prop.proposal_id,
                    skill_id=prop.skill_id,
                    active_version=prop.baseline_version,
                    status=LearningProposalStatus.AUTHORIZATION_PENDING,
                    error_code=gov_reason.split(":")[0],
                    reason=gov_reason,
                )

            # Baseline version & canonical path check
            active_rec = self.get_active_version(prop.skill_id)
            if active_rec is not None and active_rec.version != prop.baseline_version:
                return PromotionResult(
                    promoted=False,
                    proposal_id=prop.proposal_id,
                    skill_id=prop.skill_id,
                    active_version=active_rec.version,
                    status=prop.status,
                    error_code="BASELINE_VERSION_MISMATCH",
                    reason=f"Expected baseline '{prop.baseline_version}', active is '{active_rec.version}'.",
                )

            skill_dir = self._confine_skill_dir(prop.skill_id)
            canonical_target = self.canonical_lessons_path(prop.skill_id)
            if canonical_target.exists():
                baseline_bytes = canonical_target.read_bytes()
                baseline_digest = _sha256_bytes(baseline_bytes)
            else:
                baseline_bytes = b""
                baseline_digest = _sha256_bytes(b"")

            tx_id = f"ptx-{uuid.uuid4().hex[:14]}"
            snapshot_dir = skill_dir / ".versions" / prop.baseline_version
            snapshot_file = snapshot_dir / "LESSONS_LEARNED.md"
            now_iso = _utc_iso()

            # Step 5: Persist durable INTENT_RECORDED BEFORE any filesystem mutation
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE")
                conn.execute(
                    """
                    INSERT INTO skill_promotion_journal (
                        promotion_transaction_id, proposal_id, skill_id,
                        baseline_version, baseline_digest, candidate_digest,
                        transaction_state, intent_timestamp,
                        filesystem_operation_status, database_commit_status,
                        canonical_target, snapshot_path,
                        verification_id, verification_bundle_digest, governance_decision_id,
                        schema_version
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'PENDING', 'PENDING', ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        tx_id,
                        prop.proposal_id,
                        prop.skill_id,
                        prop.baseline_version,
                        baseline_digest,
                        prop.candidate_digest,
                        PromotionTransactionState.INTENT_RECORDED.value,
                        now_iso,
                        str(canonical_target),
                        str(snapshot_file),
                        latest_binding.verification_id,
                        latest_binding.verification_bundle_digest,
                        governance_decision_id,
                        PROMOTION_SCHEMA_VERSION,
                    ),
                )
                self._write_audit(conn, prop.proposal_id, "PROMOTION_INTENT_RECORDED", True, {"tx_id": tx_id})
                conn.execute("COMMIT")
            except Exception:
                if conn.in_transaction:
                    conn.execute("ROLLBACK")
                raise
            finally:
                conn.close()

            if crash_hook:
                crash_hook("BEFORE_SNAPSHOT", tx_id)

            # Step 6-8: Create baseline snapshot (without overwriting existing snapshot) & persist SNAPSHOT_READY
            if not snapshot_file.exists():
                _atomic_write_bytes(snapshot_file, baseline_bytes)
            if _sha256_file(snapshot_file) != baseline_digest:
                self._abort_journal(tx_id, "SNAPSHOT_DIGEST_MISMATCH", "Baseline snapshot digest verification failed.")
                return PromotionResult(
                    promoted=False,
                    promotion_transaction_id=tx_id,
                    proposal_id=prop.proposal_id,
                    skill_id=prop.skill_id,
                    active_version=prop.baseline_version,
                    status=prop.status,
                    error_code="SNAPSHOT_DIGEST_MISMATCH",
                    reason="Baseline snapshot digest mismatch.",
                )

            self._update_journal_state(tx_id, PromotionTransactionState.SNAPSHOT_READY, fs_status="PENDING", db_status="PENDING")

            if crash_hook:
                crash_hook("BEFORE_REPLACE", tx_id)

            # Step 9-11: Immediate promotion-time TOCTOU recheck & candidate digest re-hash
            cand_dir = skill_dir / ".candidates" / prop.proposal_id
            rechecked = recheck_artifact_bundle(verification_bundle, workspace_root=cand_dir)
            if rechecked.verdict != ArtifactVerificationVerdict.VERIFIED:
                self._abort_journal(tx_id, "TOCTOU_MUTATION_DETECTED", "; ".join(rechecked.failure_reasons))
                return PromotionResult(
                    promoted=False,
                    promotion_transaction_id=tx_id,
                    proposal_id=prop.proposal_id,
                    skill_id=prop.skill_id,
                    active_version=prop.baseline_version,
                    status=LearningProposalStatus.REJECTED,
                    error_code="TOCTOU_MUTATION_DETECTED",
                    reason="; ".join(rechecked.failure_reasons),
                )

            staged_file = cand_dir / "LESSONS_LEARNED.md"
            staged_bytes = staged_file.read_bytes() if staged_file.is_file() else b""
            if _sha256_bytes(staged_bytes) != prop.candidate_digest:
                self._abort_journal(tx_id, "CANDIDATE_DIGEST_MISMATCH", "Staged candidate bytes differ from proposal.")
                return PromotionResult(
                    promoted=False,
                    promotion_transaction_id=tx_id,
                    proposal_id=prop.proposal_id,
                    skill_id=prop.skill_id,
                    active_version=prop.baseline_version,
                    status=LearningProposalStatus.REJECTED,
                    error_code="CANDIDATE_DIGEST_MISMATCH",
                    reason="Staged candidate digest differs from Phase A immutable proposal.",
                )

            # Step 12-17: Atomic os.replace() on canonical target & post-replace digest verification
            _atomic_write_bytes(canonical_target, staged_bytes)
            if _sha256_file(canonical_target) != prop.candidate_digest:
                self._abort_journal(tx_id, "POST_REPLACE_DIGEST_MISMATCH", "Canonical file digest mismatch after replace.")
                return PromotionResult(
                    promoted=False,
                    promotion_transaction_id=tx_id,
                    proposal_id=prop.proposal_id,
                    skill_id=prop.skill_id,
                    active_version=prop.baseline_version,
                    status=prop.status,
                    error_code="POST_REPLACE_DIGEST_MISMATCH",
                    reason="Canonical digest mismatch after os.replace().",
                )

            if crash_hook:
                crash_hook("AFTER_REPLACE_BEFORE_JOURNAL", tx_id)

            self._update_journal_state(tx_id, PromotionTransactionState.FS_REPLACED, fs_status="REPLACED", db_status="PENDING")

            if crash_hook:
                crash_hook("BEFORE_DB_COMMIT", tx_id)

            # Step 18-20: Persist version history, PROMOTED proposal, DB_COMMITTED journal, and SYNC_PENDING
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE")
                conn.execute("UPDATE skill_version_history SET is_active = 0 WHERE skill_id = ?", (prop.skill_id,))
                ver_rec_id = f"ver-{uuid.uuid4().hex[:14]}"
                conn.execute(
                    """
                    INSERT INTO skill_version_history (
                        version_record_id, skill_id, version, proposal_id, promotion_transaction_id,
                        candidate_digest, baseline_version, baseline_digest,
                        verification_id, verification_bundle_digest, governance_decision_id,
                        snapshot_path, promoted_at, is_active
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
                    """,
                    (
                        ver_rec_id,
                        prop.skill_id,
                        prop.target_version,
                        prop.proposal_id,
                        tx_id,
                        prop.candidate_digest,
                        prop.baseline_version,
                        baseline_digest,
                        latest_binding.verification_id,
                        latest_binding.verification_bundle_digest,
                        governance_decision_id,
                        str(snapshot_file),
                        _utc_iso(),
                    ),
                )
                conn.execute(
                    "UPDATE skill_learning_proposals SET status = ?, updated_at = ? WHERE proposal_id = ?",
                    (LearningProposalStatus.PROMOTED.value, _utc_iso(), prop.proposal_id),
                )
                conn.execute(
                    """
                    UPDATE skill_promotion_journal
                    SET transaction_state = ?, database_commit_status = 'COMMITTED'
                    WHERE promotion_transaction_id = ?
                    """,
                    (PromotionTransactionState.DB_COMMITTED.value, tx_id),
                )
                self._write_audit(
                    conn,
                    prop.proposal_id,
                    "SKILL_CANONICAL_PROMOTED",
                    True,
                    {"tx_id": tx_id, "skill_id": prop.skill_id, "version": prop.target_version},
                )
                conn.execute("COMMIT")
            except Exception:
                if conn.in_transaction:
                    conn.execute("ROLLBACK")
                raise
            finally:
                conn.close()

            if crash_hook:
                crash_hook("AFTER_DB_COMMIT", tx_id)

            return PromotionResult(
                promoted=True,
                promotion_transaction_id=tx_id,
                proposal_id=prop.proposal_id,
                skill_id=prop.skill_id,
                active_version=prop.target_version,
                previous_version=prop.baseline_version,
                status=LearningProposalStatus.PROMOTED,
                canonical_digest=prop.candidate_digest,
                reason=f"Promoted {prop.skill_id}@{prop.target_version} canonically.",
            )

