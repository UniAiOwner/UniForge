"""WS-04: Enforceable Skill Lifecycle State Machine & Governance Gate."""
from __future__ import annotations

from datetime import datetime, timezone
from enum import StrEnum
from typing import Any, Dict, FrozenSet, List, Optional, Protocol

from pydantic import BaseModel, Field


class PolicyAuthorizationStatus(StrEnum):
    POLICY_ALLOWED = "POLICY_ALLOWED"
    POLICY_DENIED = "POLICY_DENIED"
    POLICY_REQUIRES_HUMAN_APPROVAL = "POLICY_REQUIRES_HUMAN_APPROVAL"


class HumanApprovalStatus(StrEnum):
    NOT_REQUIRED = "NOT_REQUIRED"
    PENDING_APPROVAL = "PENDING_APPROVAL"
    HUMAN_APPROVED = "HUMAN_APPROVED"
    HUMAN_REJECTED = "HUMAN_REJECTED"
    APPROVAL_EXPIRED = "APPROVAL_EXPIRED"
    APPROVAL_REVOKED = "APPROVAL_REVOKED"


_MACHINE_APPROVER_IDS: FrozenSet[str] = frozenset({
    "unigov-policy-engine",
    "policy-engine",
    "system",
    "auto",
    "bot",
    "agent",
})


class SkillLifecycleState(StrEnum):
    DISCOVERED = "DISCOVERED"
    PARSED = "PARSED"
    IDENTIFIED = "IDENTIFIED"
    INTEGRITY_VERIFIED = "INTEGRITY_VERIFIED"
    TRUST_VERIFIED = "TRUST_VERIFIED"
    DEPENDENCIES_RESOLVED = "DEPENDENCIES_RESOLVED"
    COMPATIBILITY_TESTED = "COMPATIBILITY_TESTED"
    GOVERNANCE_APPROVED = "GOVERNANCE_APPROVED"
    AVAILABLE = "AVAILABLE"
    DEPRECATED = "DEPRECATED"
    REVOKED = "REVOKED"


FORWARD_PIPELINE: tuple[SkillLifecycleState, ...] = (
    SkillLifecycleState.DISCOVERED,
    SkillLifecycleState.PARSED,
    SkillLifecycleState.IDENTIFIED,
    SkillLifecycleState.INTEGRITY_VERIFIED,
    SkillLifecycleState.TRUST_VERIFIED,
    SkillLifecycleState.DEPENDENCIES_RESOLVED,
    SkillLifecycleState.COMPATIBILITY_TESTED,
    SkillLifecycleState.GOVERNANCE_APPROVED,
    SkillLifecycleState.AVAILABLE,
)

LEGAL_TRANSITIONS: Dict[SkillLifecycleState, FrozenSet[SkillLifecycleState]] = {
    SkillLifecycleState.DISCOVERED: frozenset({SkillLifecycleState.PARSED, SkillLifecycleState.REVOKED}),
    SkillLifecycleState.PARSED: frozenset({SkillLifecycleState.IDENTIFIED, SkillLifecycleState.REVOKED}),
    SkillLifecycleState.IDENTIFIED: frozenset({SkillLifecycleState.INTEGRITY_VERIFIED, SkillLifecycleState.REVOKED}),
    SkillLifecycleState.INTEGRITY_VERIFIED: frozenset({SkillLifecycleState.TRUST_VERIFIED, SkillLifecycleState.REVOKED}),
    SkillLifecycleState.TRUST_VERIFIED: frozenset({SkillLifecycleState.DEPENDENCIES_RESOLVED, SkillLifecycleState.REVOKED}),
    SkillLifecycleState.DEPENDENCIES_RESOLVED: frozenset({SkillLifecycleState.COMPATIBILITY_TESTED, SkillLifecycleState.REVOKED}),
    SkillLifecycleState.COMPATIBILITY_TESTED: frozenset({SkillLifecycleState.GOVERNANCE_APPROVED, SkillLifecycleState.REVOKED}),
    SkillLifecycleState.GOVERNANCE_APPROVED: frozenset({SkillLifecycleState.AVAILABLE, SkillLifecycleState.REVOKED}),
    SkillLifecycleState.AVAILABLE: frozenset({SkillLifecycleState.DEPRECATED, SkillLifecycleState.REVOKED}),
    SkillLifecycleState.DEPRECATED: frozenset({SkillLifecycleState.REVOKED}),
    SkillLifecycleState.REVOKED: frozenset(),  # Terminal unless explicit authorized reactivation
}

# Transitions requiring non-empty verified evidence IDs
GATED_EVIDENCE_TRANSITIONS: FrozenSet[tuple[SkillLifecycleState, SkillLifecycleState]] = frozenset({
    (SkillLifecycleState.DISCOVERED, SkillLifecycleState.PARSED),
    (SkillLifecycleState.PARSED, SkillLifecycleState.IDENTIFIED),
    (SkillLifecycleState.IDENTIFIED, SkillLifecycleState.INTEGRITY_VERIFIED),
    (SkillLifecycleState.INTEGRITY_VERIFIED, SkillLifecycleState.TRUST_VERIFIED),
    (SkillLifecycleState.TRUST_VERIFIED, SkillLifecycleState.DEPENDENCIES_RESOLVED),
    (SkillLifecycleState.DEPENDENCIES_RESOLVED, SkillLifecycleState.COMPATIBILITY_TESTED),
    (SkillLifecycleState.COMPATIBILITY_TESTED, SkillLifecycleState.GOVERNANCE_APPROVED),
    (SkillLifecycleState.GOVERNANCE_APPROVED, SkillLifecycleState.AVAILABLE),
})


class GovernanceApprovalDecision(BaseModel):
    """Authoritative governance decision supplied by UniGov (via Port)."""

    approved: bool
    decision_id: str = Field(..., min_length=1)
    approver_id: str = Field(..., min_length=1)
    human_approved: bool = False
    reason: str = ""
    expires_at: Optional[datetime] = None
    policy_status: PolicyAuthorizationStatus = PolicyAuthorizationStatus.POLICY_ALLOWED
    human_approval_status: HumanApprovalStatus = HumanApprovalStatus.NOT_REQUIRED
    approval_request_id: Optional[str] = None
    operation_id: Optional[str] = None
    approver_role: Optional[str] = None
    decision_timestamp: Optional[datetime] = None
    approval_scope: Dict[str, Any] = Field(default_factory=dict)
    evidence_refs: List[str] = Field(default_factory=list)
    correlation_id: Optional[str] = None
    policy_context: Dict[str, Any] = Field(default_factory=dict)

    def is_valid(self, now: Optional[datetime] = None) -> bool:
        if not self.approved:
            return False
        if self.policy_status == PolicyAuthorizationStatus.POLICY_DENIED:
            return False
        if self.human_approval_status in (
            HumanApprovalStatus.PENDING_APPROVAL,
            HumanApprovalStatus.HUMAN_REJECTED,
            HumanApprovalStatus.APPROVAL_EXPIRED,
            HumanApprovalStatus.APPROVAL_REVOKED,
        ):
            return False
        if self.policy_status == PolicyAuthorizationStatus.POLICY_REQUIRES_HUMAN_APPROVAL:
            if not (
                self.human_approved
                and self.human_approval_status == HumanApprovalStatus.HUMAN_APPROVED
            ):
                return False
        if self.expires_at is not None:
            ref = now or datetime.now(timezone.utc)
            exp = self.expires_at
            if exp.tzinfo is None:
                exp = exp.replace(tzinfo=timezone.utc)
            if ref >= exp:
                return False
        return True

    def is_human_approval_authentic(self, now: Optional[datetime] = None) -> bool:
        """Verify this decision carries genuine, non-machine human approval evidence."""
        if not self.is_valid(now=now):
            return False
        if not self.human_approved or self.human_approval_status != HumanApprovalStatus.HUMAN_APPROVED:
            return False
        actor = self.approver_id.strip().lower()
        if not actor or actor in _MACHINE_APPROVER_IDS:
            return False
        if self.decision_timestamp is None:
            return False
        return bool(self.approval_request_id or self.decision_id)


class GovernanceApprovalPort(Protocol):
    """Hexagonal Port isolating UniSkill from direct UniGov package coupling."""

    def request_skill_approval(
        self,
        *,
        skill_id: str,
        version: str,
        target_state: SkillLifecycleState,
        evidence_ids: List[str],
    ) -> GovernanceApprovalDecision:
        ...


class LifecycleTransitionError(ValueError):
    """Raised when a lifecycle transition violates state machine or gate rules."""


class LifecycleConcurrencyError(RuntimeError):
    """Raised on optimistic concurrency version mismatch."""


class LifecycleTransitionEvent(BaseModel):
    skill_id: str
    version: str
    from_state: SkillLifecycleState
    to_state: SkillLifecycleState
    event_version: int
    evidence_ids: List[str]
    actor_id: str
    reason: str = ""
    governance_decision_id: Optional[str] = None
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class SkillLifecycleMachine:
    """Enforceable state machine for a single (skill_id, version) instance."""

    def __init__(
        self,
        skill_id: str,
        version: str,
        initial_state: SkillLifecycleState = SkillLifecycleState.DISCOVERED,
        event_version: int = 0,
    ) -> None:
        self.skill_id = skill_id
        self.version = version
        self.state = initial_state
        self.event_version = event_version

    def transition(
        self,
        target_state: SkillLifecycleState,
        *,
        evidence_ids: Optional[List[str]] = None,
        actor_id: str = "uniskill-lifecycle",
        expected_version: Optional[int] = None,
        governance_port: Optional[GovernanceApprovalPort] = None,
        reason: str = "",
    ) -> LifecycleTransitionEvent:
        if expected_version is not None and expected_version != self.event_version:
            raise LifecycleConcurrencyError(
                f"Concurrent lifecycle update conflict for {self.skill_id}@{self.version}: "
                f"expected event_version={expected_version}, actual={self.event_version}"
            )

        if self.state == SkillLifecycleState.REVOKED:
            raise LifecycleTransitionError(
                f"Skill {self.skill_id}@{self.version} is REVOKED; normal transitions are forbidden."
            )

        allowed = LEGAL_TRANSITIONS.get(self.state, frozenset())
        if target_state not in allowed:
            raise LifecycleTransitionError(
                f"Illegal lifecycle transition {self.state.value} -> {target_state.value} "
                f"for {self.skill_id}@{self.version}"
            )

        ev_ids = [e.strip() for e in (evidence_ids or []) if isinstance(e, str) and e.strip()]
        if (self.state, target_state) in GATED_EVIDENCE_TRANSITIONS and not ev_ids:
            raise LifecycleTransitionError(
                f"Transition {self.state.value} -> {target_state.value} requires valid evidence_ids."
            )

        decision_id: Optional[str] = None
        if target_state in (SkillLifecycleState.GOVERNANCE_APPROVED, SkillLifecycleState.AVAILABLE):
            if governance_port is None:
                raise LifecycleTransitionError(
                    f"Transition to {target_state.value} requires an authoritative GovernanceApprovalPort (fail-closed)."
                )
            decision = governance_port.request_skill_approval(
                skill_id=self.skill_id,
                version=self.version,
                target_state=target_state,
                evidence_ids=ev_ids,
            )
            if not decision.is_valid():
                raise LifecycleTransitionError(
                    f"Governance denied or expired for {self.skill_id}@{self.version}: "
                    f"{decision.reason or 'NOT_APPROVED'}"
                )
            decision_id = decision.decision_id

        prev_state = self.state
        self.state = target_state
        self.event_version += 1

        return LifecycleTransitionEvent(
            skill_id=self.skill_id,
            version=self.version,
            from_state=prev_state,
            to_state=target_state,
            event_version=self.event_version,
            evidence_ids=ev_ids,
            actor_id=actor_id,
            reason=reason,
            governance_decision_id=decision_id,
        )

    def reactivate_from_revoked(
        self,
        *,
        governance_port: GovernanceApprovalPort,
        evidence_ids: List[str],
        actor_id: str,
        reason: str,
    ) -> LifecycleTransitionEvent:
        """Explicit authorized reactivation from REVOKED back to DISCOVERED (never directly to AVAILABLE)."""
        if self.state != SkillLifecycleState.REVOKED:
            raise LifecycleTransitionError("reactivate_from_revoked only applies to REVOKED skills.")
        if not evidence_ids:
            raise LifecycleTransitionError("Revocation recovery requires valid evidence_ids.")

        decision = governance_port.request_skill_approval(
            skill_id=self.skill_id,
            version=self.version,
            target_state=SkillLifecycleState.DISCOVERED,
            evidence_ids=evidence_ids,
        )
        if not decision.is_valid() or not decision.human_approved:
            raise LifecycleTransitionError(
                "Reactivating a REVOKED skill requires a valid human_approved governance decision."
            )

        self.state = SkillLifecycleState.DISCOVERED
        self.event_version += 1
        return LifecycleTransitionEvent(
            skill_id=self.skill_id,
            version=self.version,
            from_state=SkillLifecycleState.REVOKED,
            to_state=SkillLifecycleState.DISCOVERED,
            event_version=self.event_version,
            evidence_ids=list(evidence_ids),
            actor_id=actor_id,
            reason=reason,
            governance_decision_id=decision.decision_id,
        )
