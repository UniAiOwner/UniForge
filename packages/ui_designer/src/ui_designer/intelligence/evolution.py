"""E06: Controlled Design Evolution Engine (`WS-08`)."""

from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from typing import Dict, List, Optional, Protocol

from ui_designer.core.intelligence_models import (
    DesignPatternCard,
    EvolutionProposal,
    KnowledgePromotionDecision,
    PromotionResult,
    ProposalType,
    SyncState,
    TrustTier,
)
from ui_designer.core.models import ApprovalStatus, AuditReport, LayerStatus
from ui_designer.intelligence.design_learning import DesignLearningEngine


class GovernanceApprovalPort(Protocol):
    """Injectable approval boundary (full UniGov adapter belongs to P6)."""

    def request_approval(self, proposal: EvolutionProposal) -> KnowledgePromotionDecision:
        ...


class DesignEvolutionEngine:
    """Produces evidence-backed evolution proposals; blocks unverified or unapproved promotions."""

    def __init__(self, learning_engine: Optional[DesignLearningEngine] = None) -> None:
        self.learning_engine = learning_engine if learning_engine is not None else DesignLearningEngine()
        self._proposals: Dict[str, EvolutionProposal] = {}
        self._history: List[str] = []

    def propose_from_audit(
        self,
        audit_report: AuditReport,
        *,
        source_patterns: Optional[List[DesignPatternCard]] = None,
        requires_runtime_proof: bool = False,
    ) -> List[EvolutionProposal]:
        """Create DRAFT EvolutionProposals from confirmed static findings (rejects UNVERIFIED/runtime claims)."""
        if requires_runtime_proof and audit_report.runtime_overall_status == LayerStatus.UNVERIFIED:
            raise ValueError(
                "Cannot create visual/runtime evolution proposal when runtime_overall_status is UNVERIFIED."
            )

        now = datetime.now(timezone.utc).isoformat()
        pattern_ids = [p.pattern_id for p in (source_patterns or [])]
        proposals: List[EvolutionProposal] = []
        for layer in audit_report.layers:
            for finding in layer.findings:
                if finding.status == LayerStatus.UNVERIFIED:
                    continue
                if finding.status not in {LayerStatus.FAIL, LayerStatus.WARN}:
                    continue
                key = hashlib.sha256(f"{finding.finding_id}:{finding.rule_id}".encode("utf-8")).hexdigest()[:12]
                prop = EvolutionProposal(
                    proposal_id=f"evo-{key}",
                    proposal_type=(
                        ProposalType.ACCESSIBILITY_IMPROVEMENT
                        if layer.layer_id.value in {"L09", "L13"}
                        else ProposalType.COMPONENT_GUIDANCE
                    ),
                    source_pattern_ids=pattern_ids,
                    input_evidence_ids=[finding.finding_id],
                    affected_domains=["GENERAL"],
                    affected_layers=[finding.layer_id],
                    proposed_change=finding.remediation,
                    reason=finding.evidence,
                    expected_benefit=f"Resolve static {finding.rule_id} finding.",
                    known_risks=["Static finding only; requires P5 runtime verification after implementation."],
                    confidence=finding.confidence,
                    approval_status=ApprovalStatus.DRAFT,
                    created_at=now,
                )
                self._proposals[prop.proposal_id] = prop
                self._history.append(f"CREATED:{prop.proposal_id}")
                proposals.append(prop)
        return proposals

    def propose_from_feedback(
        self,
        *,
        title: str,
        proposed_change: str,
        reason: str,
        affected_domains: Optional[List[str]] = None,
        source_pattern: Optional[DesignPatternCard] = None,
    ) -> EvolutionProposal:
        """Create a DRAFT EvolutionProposal from structured user feedback."""
        if source_pattern is not None and source_pattern.trust_tier in {TrustTier.T0_UNTRUSTED, TrustTier.T1_QUARANTINED}:
            raise PermissionError("Cannot evolve knowledge from untrusted or quarantined pattern")
        now = datetime.now(timezone.utc).isoformat()
        key = hashlib.sha256(f"{title}:{proposed_change}".encode("utf-8")).hexdigest()[:12]
        prop = EvolutionProposal(
            proposal_id=f"evo-{key}",
            proposal_type=ProposalType.PATTERN_UPDATE,
            source_pattern_ids=[source_pattern.pattern_id] if source_pattern else [],
            input_evidence_ids=["structured_feedback"],
            affected_domains=affected_domains or ["GENERAL"],
            affected_layers=source_pattern.applicable_layers if source_pattern else [],
            proposed_change=proposed_change,
            reason=reason,
            expected_benefit=title,
            known_risks=["Requires governance approval and regression tests before promotion."],
            confidence=0.7,
            approval_status=ApprovalStatus.DRAFT,
            created_at=now,
        )
        self._proposals[prop.proposal_id] = prop
        self._history.append(f"CREATED:{prop.proposal_id}")
        return prop

    def approve_and_promote(
        self,
        proposal_id: str,
        pattern: DesignPatternCard,
        decision: KnowledgePromotionDecision,
        *,
        tests_passed: bool,
    ) -> PromotionResult:
        """Enforce test gate + governance approval before staging & promoting a pattern."""
        if proposal_id not in self._proposals:
            raise KeyError(f"Unknown proposal_id '{proposal_id}'")
        prop = self._proposals[proposal_id]
        if not tests_passed:
            return PromotionResult(
                record_id=proposal_id,
                sync_state=SyncState.REJECTED,
                promoted=False,
                reason="Promotion blocked: required verification tests did not pass.",
            )
        if not decision.approved:
            prop.approval_status = ApprovalStatus.SUPERSEDED
            self._history.append(f"REJECTED:{proposal_id}")
            return PromotionResult(
                record_id=proposal_id,
                sync_state=SyncState.REJECTED,
                promoted=False,
                reason=f"Governance rejected: {decision.reason}",
            )

        prop.approval_status = ApprovalStatus.APPROVED
        staged = self.learning_engine.stage_for_sync(pattern)
        res = self.learning_engine.promote_staged(staged.record_id, decision)
        self._history.append(f"PROMOTED:{proposal_id}:{res.sync_state.value}")
        return res

    def rollback_proposal(self, proposal_id: str) -> EvolutionProposal:
        """Mark an approved/draft proposal SUPERSEDED for deterministic audit rollback."""
        if proposal_id not in self._proposals:
            raise KeyError(f"Unknown proposal_id '{proposal_id}'")
        prop = self._proposals[proposal_id]
        prop.approval_status = ApprovalStatus.SUPERSEDED
        self._history.append(f"ROLLBACK:{proposal_id}")
        return prop

    def get_history(self) -> List[str]:
        return list(self._history)
