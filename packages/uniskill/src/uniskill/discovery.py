"""WS-07 & WS-08: Deterministic Task Understanding, Capability Discovery & Routing."""
from __future__ import annotations

import re
from enum import StrEnum
from typing import Any, Dict, List, Optional, Set, Tuple

from pydantic import BaseModel, Field

from uniskill.contracts.evidence import TrustTier
from uniskill.contracts.lifecycle import SkillLifecycleState
from uniskill.contracts.manifest import SkillManifest


class RiskLevel(StrEnum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class ComplexityLevel(StrEnum):
    SIMPLE = "SIMPLE"
    MODERATE = "MODERATE"
    COMPLEX = "COMPLEX"


class TaskSpecification(BaseModel):
    """WS-07 Task Specification Contract."""

    task_id: str = Field(..., min_length=1)
    objective: str = Field(..., min_length=3)
    expected_outputs: List[str] = Field(default_factory=list)
    constraints: List[str] = Field(default_factory=list)
    required_capabilities: List[str] = Field(default_factory=list)
    optional_capabilities: List[str] = Field(default_factory=list)
    environment_requirements: Dict[str, Any] = Field(default_factory=dict)
    acceptance_criteria: List[str] = Field(default_factory=list)


class TaskProfile(BaseModel):
    """Structured deterministic task profile produced by WS-07."""

    task_id: str
    objective: str
    required_capabilities: List[str]
    optional_capabilities: List[str]
    risk_level: RiskLevel
    complexity: ComplexityLevel
    ambiguous: bool = False
    ambiguity_reasons: List[str] = Field(default_factory=list)
    environment_requirements: Dict[str, Any] = Field(default_factory=dict)
    acceptance_criteria: List[str] = Field(default_factory=list)


_CAPABILITY_KEYWORD_HINTS: Dict[str, Tuple[str, ...]] = {
    "kotlin.transactions": ("kotlin", "transaction", "room", "sqlite", "ledger", "billing"),
    "ledger.verify": ("invoice", "billing", "paise", "gst", "double-entry", "ledger"),
    "python.testing": ("pytest", "unittest", "python", "test", "regression"),
    "security.audit": ("security", "traversal", "sandbox", "auth", "secret", "vulnerability"),
    "android.compose": ("compose", "jetpack", "android", "camerax", "ui"),
}


def analyze_task_specification(spec: TaskSpecification) -> TaskProfile:
    """Deterministically derives structured TaskProfile from a TaskSpecification."""
    text = f"{spec.objective} {' '.join(spec.constraints)} {' '.join(spec.expected_outputs)}".lower()
    inferred_caps: List[str] = list(spec.required_capabilities)
    if not inferred_caps:
        for cap, keywords in sorted(_CAPABILITY_KEYWORD_HINTS.items()):
            if any(re.search(rf"\b{re.escape(kw)}\b", text) for kw in keywords):
                inferred_caps.append(cap)

    ambiguity_reasons: List[str] = []
    if not inferred_caps:
        ambiguity_reasons.append("No required_capabilities declared or inferred from objective.")
    if len(spec.objective.split()) < 3:
        ambiguity_reasons.append("Task objective is too terse to classify reliably.")

    if any(k in text for k in ("payment", "ledger", "security", "auth", "delete", "migration", "billing")):
        risk = RiskLevel.HIGH
    elif any(k in text for k in ("refactor", "schema", "database", "sync")):
        risk = RiskLevel.MEDIUM
    else:
        risk = RiskLevel.LOW

    cap_count = len(inferred_caps) + len(spec.optional_capabilities)
    if cap_count >= 3 or len(spec.constraints) >= 3:
        complexity = ComplexityLevel.COMPLEX
    elif cap_count == 2 or len(spec.constraints) >= 1:
        complexity = ComplexityLevel.MODERATE
    else:
        complexity = ComplexityLevel.SIMPLE

    return TaskProfile(
        task_id=spec.task_id,
        objective=spec.objective,
        required_capabilities=sorted(set(inferred_caps)),
        optional_capabilities=sorted(set(spec.optional_capabilities)),
        risk_level=risk,
        complexity=complexity,
        ambiguous=len(ambiguity_reasons) > 0,
        ambiguity_reasons=ambiguity_reasons,
        environment_requirements=dict(spec.environment_requirements),
        acceptance_criteria=list(spec.acceptance_criteria),
    )


class RegisteredSkillCandidate(BaseModel):
    manifest: SkillManifest
    lifecycle_state: SkillLifecycleState
    trust_tier: TrustTier
    historical_success_rate: float = Field(default=1.0, ge=0.0, le=1.0)
    estimated_cost: float = Field(default=1.0, ge=0.0)


class RejectedCandidate(BaseModel):
    skill_id: str
    version: str
    reasons: List[str]


class SelectedSkill(BaseModel):
    skill_id: str
    version: str
    matched_capabilities: List[str]
    rank_score: float
    trust_tier: TrustTier


class RoutingDecision(BaseModel):
    """WS-08 deterministic routing decision + Skill Decision Trace."""

    task_id: str
    sufficient_expertise: bool
    selected_skills: List[SelectedSkill] = Field(default_factory=list)
    alternative_candidates: List[SelectedSkill] = Field(default_factory=list)
    rejected_candidates: List[RejectedCandidate] = Field(default_factory=list)
    missing_capabilities: List[str] = Field(default_factory=list)
    required_capabilities: List[str] = Field(default_factory=list)
    required_trust_tier: TrustTier
    requires_governance_approval: bool = True
    decision_evidence: Dict[str, Any] = Field(default_factory=dict)


_TIER_RANK = {
    TrustTier.T0_UNTRUSTED: 0,
    TrustTier.T1_PARSED: 1,
    TrustTier.T2_INTEGRITY_VERIFIED: 2,
    TrustTier.T3_COMPATIBILITY_TESTED: 3,
    TrustTier.T4_GOVERNANCE_VERIFIED: 4,
}


def discover_and_route_skills(
    *,
    profile: TaskProfile,
    candidates: List[RegisteredSkillCandidate],
    required_trust_tier: TrustTier = TrustTier.T4_GOVERNANCE_VERIFIED,
    allowed_permissions: Optional[Set[str]] = None,
    max_selected: int = 5,
) -> RoutingDecision:
    """Deterministically filters, ranks, and explains skill selection for a TaskProfile."""
    eligible: List[SelectedSkill] = []
    rejected: List[RejectedCandidate] = []
    req_caps = set(profile.required_capabilities)
    opt_caps = set(profile.optional_capabilities)
    allowed_perms = allowed_permissions if allowed_permissions is not None else set()

    for cand in sorted(candidates, key=lambda c: (c.manifest.skill_id, c.manifest.version)):
        m = cand.manifest
        reasons: List[str] = []

        if cand.lifecycle_state != SkillLifecycleState.AVAILABLE:
            reasons.append(f"Lifecycle state is {cand.lifecycle_state.value}, not AVAILABLE.")
        if _TIER_RANK[cand.trust_tier] < _TIER_RANK[required_trust_tier]:
            reasons.append(
                f"TrustTier {cand.trust_tier.value} below required {required_trust_tier.value}."
            )
        if allowed_permissions is not None:
            bad_perms = sorted(set(m.required_permissions) - allowed_perms)
            if bad_perms:
                reasons.append(f"Unauthorized permissions: {bad_perms}")

        matched_req = sorted(set(m.capabilities) & req_caps)
        matched_opt = sorted(set(m.capabilities) & opt_caps)
        if req_caps and not matched_req:
            reasons.append("Does not cover any required_capabilities.")

        if reasons:
            rejected.append(RejectedCandidate(skill_id=m.skill_id, version=m.version, reasons=reasons))
            continue

        req_coverage = (len(matched_req) / len(req_caps)) if req_caps else 1.0
        opt_bonus = 0.1 * len(matched_opt)
        cost_penalty = 0.05 * cand.estimated_cost
        rank_score = round(
            (req_coverage * 70.0) + (cand.historical_success_rate * 25.0) + opt_bonus - cost_penalty,
            4,
        )
        eligible.append(
            SelectedSkill(
                skill_id=m.skill_id,
                version=m.version,
                matched_capabilities=sorted(set(matched_req + matched_opt)),
                rank_score=rank_score,
                trust_tier=cand.trust_tier,
            )
        )

    eligible.sort(key=lambda s: (-s.rank_score, s.skill_id, s.version))
    selected = eligible[:max_selected]
    alternatives = eligible[max_selected:]

    covered_caps: Set[str] = set()
    for s in selected:
        covered_caps.update(s.matched_capabilities)
    missing_caps = sorted(req_caps - covered_caps)

    return RoutingDecision(
        task_id=profile.task_id,
        sufficient_expertise=(len(missing_caps) == 0 and (len(selected) > 0 or not req_caps)),
        selected_skills=selected,
        alternative_candidates=alternatives,
        rejected_candidates=rejected,
        missing_capabilities=missing_caps,
        required_capabilities=profile.required_capabilities,
        required_trust_tier=required_trust_tier,
        requires_governance_approval=(profile.risk_level in (RiskLevel.HIGH, RiskLevel.CRITICAL) or bool(selected)),
        decision_evidence={
            "risk_level": profile.risk_level.value,
            "complexity": profile.complexity.value,
            "total_candidates_evaluated": len(candidates),
            "eligible_count": len(eligible),
        },
    )
