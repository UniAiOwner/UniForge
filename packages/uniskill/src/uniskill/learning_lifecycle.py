"""UF-MA-02 WP-1: Canonical Learning Proposal Contract, Safety Screening & Persistent Ledger."""

from __future__ import annotations

import json
import sqlite3
import uuid
from pathlib import Path
from typing import List, Optional

from uniskill.learning_models import (
    LEARNING_SCHEMA_VERSION,
    TRUSTED_LEARNING_SOURCES,
    EpisodeObservationRef,
    LearningClassification,
    LearningLifecycleError,
    LearningProposal,
    LearningProposalStatus,
    SafetyScreeningResult,
    VerificationEvidenceBinding,
    _detect_conflict,
    _enable_wal_mode,
    _get_db_lock,
    _utc_iso,
    compute_candidate_digest,
    compute_content_hash,
    ensure_learning_proposal_schema,
    screen_candidate_lesson,
)
from uniskill.learning_telemetry import (
    SkillOutcomeType,
    _tokenize_skill_text,
    audit_skill_hygiene,
    compute_skill_effectiveness,
    record_skill_outcome,
)

__all__ = [
    "LEARNING_SCHEMA_VERSION",
    "TRUSTED_LEARNING_SOURCES",
    "EpisodeObservationRef",
    "LearningClassification",
    "LearningLifecycleError",
    "LearningProposal",
    "LearningProposalLedger",
    "LearningProposalStatus",
    "SafetyScreeningResult",
    "SkillOutcomeType",
    "VerificationEvidenceBinding",
    "_detect_conflict",
    "_enable_wal_mode",
    "_get_db_lock",
    "_tokenize_skill_text",
    "_utc_iso",
    "audit_skill_hygiene",
    "compute_candidate_digest",
    "compute_content_hash",
    "compute_skill_effectiveness",
    "ensure_learning_proposal_schema",
    "record_skill_outcome",
    "screen_candidate_lesson",
]


class LearningProposalLedger:
    """Persistent, WAL-safe, append-only-verified proposal ledger backed by .unigov/state.db."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with _get_db_lock(self.db_path):
            conn = self._connect()
            try:
                with conn:
                    ensure_learning_proposal_schema(conn)
            finally:
                conn.close()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=30.0, isolation_level=None)
        conn.row_factory = sqlite3.Row
        _enable_wal_mode(conn, busy_timeout_ms=10000)
        return conn

    def get_schema_version(self) -> int:
        conn = self._connect()
        try:
            row = conn.execute("SELECT MAX(version) AS v FROM skill_learning_schema_version").fetchone()
            return int(row["v"]) if row and row["v"] is not None else 0
        finally:
            conn.close()

    def create_proposal(
        self,
        *,
        skill_id: str,
        baseline_version: str,
        target_version: str,
        candidate_lesson: str,
        source_component: str,
        observations: List[EpisodeObservationRef],
        source_execution_id: Optional[str] = None,
        requested_classification: LearningClassification = LearningClassification.CANDIDATE_LESSON,
    ) -> LearningProposal:
        """Screen, classify, deduplicate, and persist a candidate proposal (never auto-promotes)."""
        if not skill_id.strip():
            raise LearningLifecycleError("skill_id is required.")

        obs_ids = [o.episode_id for o in observations]
        screen = screen_candidate_lesson(
            candidate_lesson=candidate_lesson,
            source_component=source_component,
            source_observation_ids=obs_ids,
            requested_classification=requested_classification,
        )
        now_iso = _utc_iso()
        cand_digest = compute_candidate_digest(candidate_lesson)
        c_hash = compute_content_hash(skill_id, candidate_lesson)

        if not screen.accepted:
            raise LearningLifecycleError(screen.rejection_reason or "Candidate rejected by safety screening.")

        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            dup_row = conn.execute(
                """
                SELECT * FROM skill_learning_proposals
                WHERE skill_id = ? AND content_hash = ? AND status != 'REJECTED'
                ORDER BY created_at ASC LIMIT 1
                """,
                (skill_id, c_hash),
            ).fetchone()

            classification = screen.classification
            risk_level = screen.risk_level
            dup_id: Optional[str] = None
            conflict_id: Optional[str] = None
            flags = list(screen.flags)

            if dup_row is not None:
                classification = LearningClassification.DUPLICATE
                dup_id = str(dup_row["proposal_id"])
                flags.append(f"DUPLICATE_OF:{dup_id}")
            else:
                existing_rows = conn.execute(
                    """
                    SELECT proposal_id, candidate_lesson FROM skill_learning_proposals
                    WHERE skill_id = ? AND status NOT IN ('REJECTED', 'ROLLED_BACK')
                    """,
                    (skill_id,),
                ).fetchall()
                for er in existing_rows:
                    if _detect_conflict(str(er["candidate_lesson"]), candidate_lesson):
                        classification = LearningClassification.CONFLICTING
                        conflict_id = str(er["proposal_id"])
                        risk_level = "HIGH"
                        flags.append(f"CONFLICTS_WITH:{conflict_id}")
                        break

            prop_id = f"prop-{uuid.uuid4().hex[:14]}"
            initial_status = LearningProposalStatus.CLASSIFIED

            conn.execute(
                """
                INSERT INTO skill_learning_proposals (
                    proposal_id, skill_id, baseline_version, target_version,
                    candidate_lesson, candidate_digest, content_hash,
                    source_component, source_observation_ids_json, source_execution_id,
                    classification, risk_level, status, safety_flags_json,
                    duplicate_of_proposal_id, conflict_with_proposal_id,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    prop_id,
                    skill_id,
                    baseline_version,
                    target_version,
                    candidate_lesson,
                    cand_digest,
                    c_hash,
                    source_component,
                    json.dumps(obs_ids),
                    source_execution_id,
                    classification.value,
                    risk_level,
                    initial_status.value,
                    json.dumps(flags),
                    dup_id,
                    conflict_id,
                    now_iso,
                    now_iso,
                ),
            )
            conn.execute("COMMIT")
            proposal = self.get_proposal(prop_id)
            if proposal is None:
                raise RuntimeError(f"Inserted proposal '{prop_id}' could not be reloaded.")
            return proposal
        except Exception:
            if conn.in_transaction:
                conn.execute("ROLLBACK")
            raise
        finally:
            conn.close()

    def get_proposal(self, proposal_id: str) -> Optional[LearningProposal]:
        conn = self._connect()
        try:
            row = conn.execute(
                "SELECT * FROM skill_learning_proposals WHERE proposal_id = ?",
                (proposal_id,),
            ).fetchone()
            if row is None:
                return None
            return LearningProposal(
                proposal_id=row["proposal_id"],
                skill_id=row["skill_id"],
                baseline_version=row["baseline_version"],
                target_version=row["target_version"],
                candidate_lesson=row["candidate_lesson"],
                candidate_digest=row["candidate_digest"],
                content_hash=row["content_hash"],
                source_component=row["source_component"],
                source_observation_ids=json.loads(row["source_observation_ids_json"]),
                source_execution_id=row["source_execution_id"],
                classification=LearningClassification(row["classification"]),
                risk_level=row["risk_level"],
                status=LearningProposalStatus(row["status"]),
                safety_flags=json.loads(row["safety_flags_json"]),
                duplicate_of_proposal_id=row["duplicate_of_proposal_id"],
                conflict_with_proposal_id=row["conflict_with_proposal_id"],
                created_at=row["created_at"],
                updated_at=row["updated_at"],
            )
        finally:
            conn.close()

    def attach_verification_binding(
        self,
        *,
        proposal_id: str,
        verification_id: str,
        verification_bundle_digest: str,
        workspace_identity: str,
        verifier_producer_id: str,
        verdict: str,
        candidate_digest: str,
    ) -> VerificationEvidenceBinding:
        """Phase B: Append-only immutable verification evidence binding (never overwrites prior rows)."""
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute(
                "SELECT candidate_digest FROM skill_learning_proposals WHERE proposal_id = ?",
                (proposal_id,),
            ).fetchone()
            if row is None:
                raise LearningLifecycleError(f"Proposal '{proposal_id}' not found.")
            if row["candidate_digest"] != candidate_digest:
                raise LearningLifecycleError(
                    "DIGEST_BINDING_MISMATCH: Verification candidate_digest does not match immutable proposal digest."
                )

            binding_id = f"vb-{uuid.uuid4().hex[:14]}"
            now_iso = _utc_iso()
            conn.execute(
                """
                INSERT INTO skill_proposal_verifications (
                    binding_id, proposal_id, candidate_digest, verification_id,
                    verification_bundle_digest, workspace_identity, verifier_producer_id,
                    verdict, recorded_at, superseded_by
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, NULL)
                """,
                (
                    binding_id,
                    proposal_id,
                    candidate_digest,
                    verification_id,
                    verification_bundle_digest,
                    workspace_identity,
                    verifier_producer_id,
                    verdict,
                    now_iso,
                ),
            )
            new_status = (
                LearningProposalStatus.AUTHORIZATION_PENDING.value
                if verdict == "VERIFIED"
                else LearningProposalStatus.REJECTED.value
            )
            conn.execute(
                "UPDATE skill_learning_proposals SET status = ?, updated_at = ? WHERE proposal_id = ?",
                (new_status, now_iso, proposal_id),
            )
            conn.execute("COMMIT")
            return VerificationEvidenceBinding(
                binding_id=binding_id,
                proposal_id=proposal_id,
                candidate_digest=candidate_digest,
                verification_id=verification_id,
                verification_bundle_digest=verification_bundle_digest,
                workspace_identity=workspace_identity,
                verifier_producer_id=verifier_producer_id,
                verdict=verdict,
                recorded_at=now_iso,
            )
        except Exception:
            if conn.in_transaction:
                conn.execute("ROLLBACK")
            raise
        finally:
            conn.close()

    def list_verification_bindings(self, proposal_id: str) -> List[VerificationEvidenceBinding]:
        conn = self._connect()
        try:
            rows = conn.execute(
                "SELECT * FROM skill_proposal_verifications WHERE proposal_id = ? ORDER BY recorded_at ASC",
                (proposal_id,),
            ).fetchall()
            return [VerificationEvidenceBinding(**dict(r)) for r in rows]
        finally:
            conn.close()

    def transition_status(
        self,
        proposal_id: str,
        target_status: LearningProposalStatus,
        *,
        claimed_human_approver: Optional[str] = None,
        from_unimemory_only: bool = False,
    ) -> LearningProposal:
        """WP-1 fail-closed transition guard: blocks APPROVED/PROMOTED from unauthenticated claims."""
        if from_unimemory_only:
            raise LearningLifecycleError(
                "AUTHORITY_VIOLATION: UniMemory observation cannot authorize skill promotion or approval."
            )
        if target_status in (LearningProposalStatus.APPROVED, LearningProposalStatus.PROMOTED):
            raise LearningLifecycleError(
                f"FAIL_CLOSED: Transition to '{target_status.value}' is blocked in WP-1; "
                f"caller-supplied approver '{claimed_human_approver or ''}' is not an authenticated principal."
            )
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute(
                "SELECT proposal_id FROM skill_learning_proposals WHERE proposal_id = ?",
                (proposal_id,),
            ).fetchone()
            if row is None:
                raise LearningLifecycleError(f"Proposal '{proposal_id}' not found.")
            conn.execute(
                "UPDATE skill_learning_proposals SET status = ?, updated_at = ? WHERE proposal_id = ?",
                (target_status.value, _utc_iso(), proposal_id),
            )
            conn.execute("COMMIT")
            proposal = self.get_proposal(proposal_id)
            if proposal is None:
                raise RuntimeError(f"Updated proposal '{proposal_id}' could not be reloaded.")
            return proposal
        except Exception:
            if conn.in_transaction:
                conn.execute("ROLLBACK")
            raise
        finally:
            conn.close()
