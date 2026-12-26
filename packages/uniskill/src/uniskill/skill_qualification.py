"""Skill Qualification Gate for generated/learned skills in UniSkill."""

from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from enum import StrEnum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class SkillQualificationError(ValueError):
    """Raised when a skill qualification invariant or state transition is violated."""


class SkillQualificationState(StrEnum):
    """Lifecycle states enforced by ``SkillQualificationGate``."""

    UNTRUSTED = "UNTRUSTED"
    READY_FOR_GOVERNANCE_PROMOTION = "READY_FOR_GOVERNANCE_PROMOTION"
    PROMOTED = "PROMOTED"
    QUARANTINED = "QUARANTINED"
    ROLLED_BACK = "ROLLED_BACK"


def _utc_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def compute_skill_digest(content: str) -> str:
    """Compute deterministic SHA-256 hex digest of skill content."""
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


class ProvenanceRecord(BaseModel):
    """Origin and cryptographic source metadata for a generated skill."""

    source_type: str = Field(..., min_length=1)
    generator_id: str = Field(..., min_length=1)
    source_digest: str = Field(..., min_length=1)
    source_revision: Optional[str] = None
    created_at: str = Field(default_factory=_utc_iso)
    metadata: Dict[str, Any] = Field(default_factory=dict)


class RegressionTestEvidence(BaseModel):
    """Empirical regression test evidence bound to a specific skill artifact digest."""

    evidence_id: str = Field(..., min_length=1)
    suite_name: str = Field(..., min_length=1)
    artifact_digest: str = Field(..., min_length=1)
    passed: bool
    total_tests: int = Field(ge=0)
    passed_tests: int = Field(ge=0)
    failed_tests: int = Field(ge=0)
    recorded_at: str = Field(default_factory=_utc_iso)
    failure_summary: Optional[str] = None


class QualificationAuditEntry(BaseModel):
    """Immutable audit log entry for qualification state transitions."""

    timestamp: str = Field(default_factory=_utc_iso)
    from_state: SkillQualificationState
    to_state: SkillQualificationState
    reason: str
    evidence_id: Optional[str] = None


class SkillCandidate(BaseModel):
    """A generated or learned skill candidate subject to qualification gating."""

    skill_id: str = Field(..., min_length=1)
    version: str = Field(..., min_length=1)
    content: str
    content_digest: str = ""
    state: SkillQualificationState = SkillQualificationState.UNTRUSTED
    provenance: Optional[ProvenanceRecord] = None
    regression_evidence: List[RegressionTestEvidence] = Field(default_factory=list)
    previous_stable_version: Optional[str] = None
    previous_stable_digest: Optional[str] = None
    quarantine_reason: Optional[str] = None
    audit_trail: List[QualificationAuditEntry] = Field(default_factory=list)

    def model_post_init(self, __context: Any) -> None:
        if not self.content_digest:
            self.content_digest = compute_skill_digest(self.content)


class QualificationDecision(BaseModel):
    """Result of evaluating a ``SkillCandidate`` for governance promotion."""

    allowed: bool
    state: SkillQualificationState
    reasons: List[str] = Field(default_factory=list)


class RollbackResult(BaseModel):
    """Result of rolling back and/or quarantining a regressed skill."""

    rolled_back: bool
    restored_version: Optional[str] = None
    restored_digest: Optional[str] = None
    candidate_state: SkillQualificationState
    reason: str


class SkillQualificationGate:
    """Enforces provenance, regression evidence, promotion readiness, rollback, and quarantine."""

    def register_generated_skill(
        self,
        *,
        skill_id: str,
        version: str,
        content: str,
        provenance: Optional[ProvenanceRecord] = None,
        previous_stable_version: Optional[str] = None,
        previous_stable_digest: Optional[str] = None,
    ) -> SkillCandidate:
        """Register a newly generated skill. Always starts in ``UNTRUSTED`` state."""
        return SkillCandidate(
            skill_id=skill_id,
            version=version,
            content=content,
            content_digest=compute_skill_digest(content),
            state=SkillQualificationState.UNTRUSTED,
            provenance=provenance,
            previous_stable_version=previous_stable_version,
            previous_stable_digest=previous_stable_digest,
        )

    def attach_provenance(
        self,
        candidate: SkillCandidate,
        provenance: ProvenanceRecord,
    ) -> SkillCandidate:
        """Attach verified provenance metadata to a candidate."""
        if candidate.state == SkillQualificationState.QUARANTINED:
            raise SkillQualificationError(
                f"Cannot attach provenance to quarantined skill '{candidate.skill_id}'."
            )
        candidate.provenance = provenance
        return candidate

    def record_regression_evidence(
        self,
        candidate: SkillCandidate,
        evidence: RegressionTestEvidence,
    ) -> SkillCandidate:
        """Record regression test evidence. Failing evidence triggers quarantine (and rollback if promoted)."""
        candidate.regression_evidence.append(evidence)
        is_failure = (not evidence.passed) or (evidence.failed_tests > 0)
        if is_failure:
            reason = evidence.failure_summary or (
                f"Regression failure in suite '{evidence.suite_name}' "
                f"({evidence.failed_tests}/{evidence.total_tests} failed)."
            )
            if candidate.state == SkillQualificationState.PROMOTED:
                self.rollback_on_regression(candidate, reason=reason, quarantine=True)
            else:
                self.quarantine(candidate, reason=reason, evidence_id=evidence.evidence_id)
        return candidate

    def evaluate_for_promotion(self, candidate: SkillCandidate) -> QualificationDecision:
        """Verify provenance and regression test evidence before allowing governance promotion."""
        reasons: List[str] = []

        if candidate.state == SkillQualificationState.QUARANTINED:
            reasons.append(
                f"Skill is QUARANTINED: {candidate.quarantine_reason or 'regression or safety block'}"
            )
            return QualificationDecision(
                allowed=False,
                state=candidate.state,
                reasons=reasons,
            )

        if candidate.state == SkillQualificationState.ROLLED_BACK:
            reasons.append("Skill was ROLLED_BACK and cannot be promoted without re-qualification.")
            return QualificationDecision(
                allowed=False,
                state=candidate.state,
                reasons=reasons,
            )

        if candidate.provenance is None:
            reasons.append("Missing provenance record.")
        else:
            if not candidate.provenance.generator_id.strip():
                reasons.append("Provenance missing generator_id.")
            if not candidate.provenance.source_digest.strip():
                reasons.append("Provenance missing source_digest.")

        matching_evidence = [
            ev
            for ev in candidate.regression_evidence
            if ev.artifact_digest == candidate.content_digest
        ]

        if not matching_evidence:
            reasons.append("Missing regression test evidence matching candidate content_digest.")
        else:
            failing = [ev for ev in matching_evidence if (not ev.passed or ev.failed_tests > 0)]
            passing = [
                ev
                for ev in matching_evidence
                if ev.passed and ev.failed_tests == 0 and ev.total_tests > 0 and ev.passed_tests == ev.total_tests
            ]
            if failing:
                reasons.append("Failing regression test evidence present for candidate digest.")
            elif not passing:
                reasons.append("No complete passing regression test evidence (total_tests > 0) found.")

        if reasons:
            return QualificationDecision(
                allowed=False,
                state=candidate.state,
                reasons=reasons,
            )

        prev_state = candidate.state
        if prev_state != SkillQualificationState.READY_FOR_GOVERNANCE_PROMOTION:
            candidate.state = SkillQualificationState.READY_FOR_GOVERNANCE_PROMOTION
            candidate.audit_trail.append(
                QualificationAuditEntry(
                    from_state=prev_state,
                    to_state=SkillQualificationState.READY_FOR_GOVERNANCE_PROMOTION,
                    reason="Provenance and regression test evidence verified.",
                    evidence_id=matching_evidence[-1].evidence_id,
                )
            )
        return QualificationDecision(
            allowed=True,
            state=candidate.state,
            reasons=[],
        )

    def mark_promoted(
        self,
        candidate: SkillCandidate,
        *,
        previous_version: Optional[str] = None,
        previous_digest: Optional[str] = None,
    ) -> SkillCandidate:
        """Transition a ``READY_FOR_GOVERNANCE_PROMOTION`` candidate to ``PROMOTED``."""
        if candidate.state != SkillQualificationState.READY_FOR_GOVERNANCE_PROMOTION:
            raise SkillQualificationError(
                f"Skill '{candidate.skill_id}' must be READY_FOR_GOVERNANCE_PROMOTION before promotion "
                f"(current state: {candidate.state.value})."
            )
        if previous_version is not None:
            candidate.previous_stable_version = previous_version
        if previous_digest is not None:
            candidate.previous_stable_digest = previous_digest

        prev_state = candidate.state
        candidate.state = SkillQualificationState.PROMOTED
        candidate.audit_trail.append(
            QualificationAuditEntry(
                from_state=prev_state,
                to_state=SkillQualificationState.PROMOTED,
                reason="Promoted after governance qualification gate.",
            )
        )
        return candidate

    def quarantine(
        self,
        candidate: SkillCandidate,
        *,
        reason: str,
        evidence_id: Optional[str] = None,
    ) -> SkillCandidate:
        """Quarantine a skill candidate so it cannot be promoted or executed."""
        prev_state = candidate.state
        candidate.state = SkillQualificationState.QUARANTINED
        candidate.quarantine_reason = reason
        candidate.audit_trail.append(
            QualificationAuditEntry(
                from_state=prev_state,
                to_state=SkillQualificationState.QUARANTINED,
                reason=reason,
                evidence_id=evidence_id,
            )
        )
        return candidate

    def rollback_on_regression(
        self,
        candidate: SkillCandidate,
        *,
        reason: str,
        quarantine: bool = True,
    ) -> RollbackResult:
        """Roll back to the previous stable version/digest and quarantine on regression."""
        prev_state = candidate.state
        target_state = (
            SkillQualificationState.QUARANTINED
            if quarantine
            else SkillQualificationState.ROLLED_BACK
        )
        candidate.state = target_state
        if quarantine:
            candidate.quarantine_reason = reason

        candidate.audit_trail.append(
            QualificationAuditEntry(
                from_state=prev_state,
                to_state=target_state,
                reason=f"Rollback on regression: {reason}",
            )
        )
        return RollbackResult(
            rolled_back=candidate.previous_stable_version is not None,
            restored_version=candidate.previous_stable_version,
            restored_digest=candidate.previous_stable_digest,
            candidate_state=candidate.state,
            reason=reason,
        )
