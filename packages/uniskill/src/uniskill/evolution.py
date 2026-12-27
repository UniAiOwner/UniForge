"""Phase 7 (WS-15 & WS-16): Verified Skill Learning & Governed Version Evolution."""
from __future__ import annotations

from collections import Counter
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from pydantic import BaseModel, Field

from uniskill.contracts.lifecycle import GovernanceApprovalPort, SkillLifecycleState
from uniskill.ecosystem import SkillDecisionTrace, VerificationStatus


class ImprovementProposal(BaseModel):
    proposal_id: str
    skill_id: str
    skill_version: str
    pattern_summary: str
    proposed_change: str
    source_correlation_ids: List[str] = Field(default_factory=list)
    requires_governance_approval: bool = True


class BenchmarkComparison(BaseModel):
    baseline_version: str
    candidate_version: str
    baseline_pass_rate: float
    candidate_pass_rate: float
    security_passed: bool
    compatibility_passed: bool
    regression_detected: bool


class EvolutionDecision(BaseModel):
    promoted: bool
    skill_id: str
    active_version: str
    previous_version: Optional[str] = None
    governance_decision_id: Optional[str] = None
    reason: str


def generate_verified_improvement_proposals(
    *,
    skill_id: str,
    skill_version: str,
    traces: List[SkillDecisionTrace],
) -> List[ImprovementProposal]:
    """WS-15: Distills improvement proposals strictly from independently verified outcomes."""
    verified_failures: List[SkillDecisionTrace] = []
    for t in traces:
        if t.verification_status in (VerificationStatus.VERIFIED_FAIL, VerificationStatus.INCONCLUSIVE):
            if any(s.startswith(f"{skill_id}@") for s in t.selected_skills):
                verified_failures.append(t)

    if not verified_failures:
        return []

    error_counts = Counter(t.error or "verification_failure" for t in verified_failures)
    proposals: List[ImprovementProposal] = []
    for idx, (err_msg, count) in enumerate(error_counts.most_common(), start=1):
        corr_ids = [t.correlation_id for t in verified_failures if (t.error or "verification_failure") == err_msg]
        proposals.append(
            ImprovementProposal(
                proposal_id=f"prop-{skill_id}-{idx}",
                skill_id=skill_id,
                skill_version=skill_version,
                pattern_summary=f"Recurring verified failure ({count}x): {err_msg}",
                proposed_change=f"Address verified failure pattern '{err_msg}' and add regression test.",
                source_correlation_ids=corr_ids,
                requires_governance_approval=True,
            )
        )
    return proposals


class SkillEvolutionEngine:
    """WS-16: Candidate comparison, governed promotion, immutable publish, and rollback."""

    def __init__(
        self,
        *,
        db_path: Optional[Path] = None,
        canonical_root: Optional[Path] = None,
        governance_verifier: Optional[Any] = None,
    ) -> None:
        self._published_versions: Dict[str, List[str]] = {}
        self._active_version: Dict[str, str] = {}
        self._deprecated: Dict[str, set[str]] = {}
        self._revoked: Dict[str, set[str]] = {}
        self._durable = None
        if db_path is not None and canonical_root is not None:
            from uniskill.promotion_engine import DurablePromotionEngine

            self._durable = DurablePromotionEngine(
                db_path=db_path,
                canonical_root=canonical_root,
                governance_verifier=governance_verifier,
            )

    @property
    def durable_engine(self) -> Any:
        if self._durable is None:
            raise RuntimeError("DurablePromotionEngine requires db_path and canonical_root.")
        return self._durable

    def promote_proposal(self, **kwargs: Any) -> Any:
        return self.durable_engine.promote_proposal(**kwargs)

    def rollback_version(self, *, skill_id: str, target_version: str, actor_id: str = "operator") -> Any:
        return self.durable_engine.rollback_version(
            skill_id=skill_id,
            target_version=target_version,
            actor_id=actor_id,
        )

    def reconcile_incomplete_promotions(self, *, skill_id: Optional[str] = None, crash_hook: Optional[Callable[[str, str], None]] = None) -> Any:
        return self.durable_engine.reconcile_incomplete_promotions(skill_id=skill_id, crash_hook=crash_hook)

    def register_baseline(self, skill_id: str, version: str) -> None:
        self._published_versions.setdefault(skill_id, [])
        if version not in self._published_versions[skill_id]:
            self._published_versions[skill_id].append(version)
        self._active_version[skill_id] = version

    def evaluate_and_promote(
        self,
        *,
        skill_id: str,
        comparison: BenchmarkComparison,
        governance_port: Optional[GovernanceApprovalPort],
        evidence_ids: List[str],
    ) -> EvolutionDecision:
        if not comparison.security_passed or not comparison.compatibility_passed:
            return EvolutionDecision(
                promoted=False,
                skill_id=skill_id,
                active_version=self._active_version.get(skill_id, comparison.baseline_version),
                reason="Candidate failed security or compatibility gates.",
            )
        if comparison.regression_detected or comparison.candidate_pass_rate < comparison.baseline_pass_rate:
            return EvolutionDecision(
                promoted=False,
                skill_id=skill_id,
                active_version=self._active_version.get(skill_id, comparison.baseline_version),
                reason="Regression detected: candidate_pass_rate below baseline.",
            )
        if not evidence_ids or governance_port is None:
            return EvolutionDecision(
                promoted=False,
                skill_id=skill_id,
                active_version=self._active_version.get(skill_id, comparison.baseline_version),
                reason="Promotion requires verified evidence_ids and GovernanceApprovalPort.",
            )
        dec = governance_port.request_skill_approval(
            skill_id=skill_id,
            version=comparison.candidate_version,
            target_state=SkillLifecycleState.AVAILABLE,
            evidence_ids=evidence_ids,
        )
        if not dec.is_valid():
            return EvolutionDecision(
                promoted=False,
                skill_id=skill_id,
                active_version=self._active_version.get(skill_id, comparison.baseline_version),
                reason=f"Governance denied promotion: {dec.reason}",
            )

        prev = self._active_version.get(skill_id)
        self._published_versions.setdefault(skill_id, [])
        if comparison.candidate_version in self._published_versions[skill_id]:
            return EvolutionDecision(
                promoted=False,
                skill_id=skill_id,
                active_version=prev or comparison.baseline_version,
                reason=f"Immutable version conflict: {comparison.candidate_version} already published.",
            )
        self._published_versions[skill_id].append(comparison.candidate_version)
        self._active_version[skill_id] = comparison.candidate_version
        return EvolutionDecision(
            promoted=True,
            skill_id=skill_id,
            active_version=comparison.candidate_version,
            previous_version=prev,
            governance_decision_id=dec.decision_id,
            reason="Candidate promoted after benchmark, security, and governance approval.",
        )

    def rollback(self, skill_id: str, target_version: str) -> EvolutionDecision:
        if target_version not in self._published_versions.get(skill_id, []):
            raise ValueError(f"Unknown version '{target_version}' for '{skill_id}'.")
        if target_version in self._revoked.get(skill_id, set()):
            raise ValueError(f"Cannot rollback to REVOKED version '{target_version}'.")
        prev = self._active_version.get(skill_id)
        self._active_version[skill_id] = target_version
        return EvolutionDecision(
            promoted=True,
            skill_id=skill_id,
            active_version=target_version,
            previous_version=prev,
            reason=f"Rolled back from {prev} to {target_version}.",
        )

    def revoke_version(self, skill_id: str, version: str) -> None:
        self._revoked.setdefault(skill_id, set()).add(version)
        if self._active_version.get(skill_id) == version:
            self._active_version.pop(skill_id, None)
