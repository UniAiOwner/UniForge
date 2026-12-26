"""Fail-Closed Evidence Assurance Gate (`univerify.assurance_gate`).

Enforces epistemic classification (`EvidenceKind`), revision binding, and
freshness invariants. Fails closed on missing/stale evidence, missing or
mismatched revision IDs, or assertion-only submissions.
"""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Literal, Optional, Sequence
from pydantic import BaseModel, Field


class EvidenceKind(str, Enum):
    """Epistemic classification of verification evidence."""

    OBSERVATION = "OBSERVATION"
    INFERENCE = "INFERENCE"
    ASSERTION = "ASSERTION"
    INDEPENDENTLY_VERIFIED = "INDEPENDENTLY_VERIFIED"


class EvidenceItem(BaseModel):
    """Single unit of evidence submitted to the EvidenceAssuranceGate."""

    evidence_id: str
    kind: EvidenceKind
    revision_id: Optional[str] = None
    source: str
    summary: str
    collected_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    ttl_seconds: Optional[int] = 3600
    artifact_digest: Optional[str] = None
    verified_by: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


class AssurancePolicy(BaseModel):
    """Policy governing fail-closed evidence evaluation."""

    require_independently_verified: bool = True
    allow_assertion_only: bool = False
    max_age_seconds: int = Field(default=3600, gt=0)
    allow_clock_skew_seconds: int = Field(default=5, ge=0)
    require_matching_revision: bool = True


class AssuranceGateResult(BaseModel):
    """Structured outcome from EvidenceAssuranceGate.evaluate()."""

    passed: bool
    verdict: Literal["RATIFIED", "REJECTED"]
    expected_revision_id: str
    accepted_evidence_ids: List[str] = Field(default_factory=list)
    rejected_reasons: List[str] = Field(default_factory=list)
    kind_counts: Dict[str, int] = Field(default_factory=dict)
    evaluated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


class EvidenceAssuranceGate:
    """Fail-closed gate validating evidence provenance, freshness, and revision binding."""

    def __init__(self, policy: Optional[AssurancePolicy] = None) -> None:
        self.policy = policy or AssurancePolicy()

    def evaluate(
        self,
        evidence_items: Sequence[EvidenceItem],
        *,
        expected_revision_id: Optional[str],
        now: Optional[datetime] = None,
    ) -> AssuranceGateResult:
        eval_now = _ensure_utc(now or datetime.now(timezone.utc))
        rev = (expected_revision_id or "").strip()
        rejected: List[str] = []
        accepted_ids: List[str] = []
        kind_counts: Dict[str, int] = {}

        if not rev:
            rejected.append("MISSING_EXPECTED_REVISION_ID: expected_revision_id is required.")

        if not evidence_items:
            rejected.append("MISSING_EVIDENCE: at least one evidence item is required.")
            return AssuranceGateResult(
                passed=False,
                verdict="REJECTED",
                expected_revision_id=rev,
                accepted_evidence_ids=[],
                rejected_reasons=rejected,
                kind_counts={},
                evaluated_at=eval_now,
            )

        for item in evidence_items:
            item_rev = (item.revision_id or "").strip()
            if not item_rev:
                rejected.append(f"MISSING_REVISION_ID: evidence '{item.evidence_id}' has no revision_id.")
                continue

            if rev and self.policy.require_matching_revision and item_rev != rev:
                rejected.append(
                    f"REVISION_MISMATCH: evidence '{item.evidence_id}' bound to '{item_rev}', "
                    f"expected '{rev}'."
                )
                continue

            if item.ttl_seconds is not None and item.ttl_seconds <= 0:
                rejected.append(
                    f"STALE_EVIDENCE: evidence '{item.evidence_id}' has non-positive ttl_seconds={item.ttl_seconds}."
                )
                continue

            collected = _ensure_utc(item.collected_at)
            age_seconds = (eval_now - collected).total_seconds()
            if age_seconds < -self.policy.allow_clock_skew_seconds:
                rejected.append(
                    f"FUTURE_TIMESTAMP_SKEW: evidence '{item.evidence_id}' timestamp exceeds clock skew."
                )
                continue

            effective_max_age = (
                min(self.policy.max_age_seconds, item.ttl_seconds)
                if item.ttl_seconds is not None
                else self.policy.max_age_seconds
            )
            if age_seconds > effective_max_age:
                rejected.append(
                    f"STALE_EVIDENCE: evidence '{item.evidence_id}' age {age_seconds:.1f}s "
                    f"exceeds max {effective_max_age}s."
                )
                continue

            accepted_ids.append(item.evidence_id)
            kind_key = item.kind.value
            kind_counts[kind_key] = kind_counts.get(kind_key, 0) + 1

        if accepted_ids:
            if (
                self.policy.require_independently_verified
                and kind_counts.get(EvidenceKind.INDEPENDENTLY_VERIFIED.value, 0) == 0
            ):
                rejected.append(
                    "MISSING_INDEPENDENT_VERIFICATION: policy requires at least one "
                    "INDEPENDENTLY_VERIFIED evidence item."
                )

            if not self.policy.allow_assertion_only:
                non_assertion_count = sum(
                    count
                    for k, count in kind_counts.items()
                    if k != EvidenceKind.ASSERTION.value
                )
                if non_assertion_count == 0:
                    rejected.append(
                        "INSUFFICIENT_EVIDENCE_KIND: assertion-only evidence cannot pass gate."
                    )

        passed = len(rejected) == 0 and len(accepted_ids) > 0
        return AssuranceGateResult(
            passed=passed,
            verdict="RATIFIED" if passed else "REJECTED",
            expected_revision_id=rev,
            accepted_evidence_ids=accepted_ids,
            rejected_reasons=rejected,
            kind_counts=kind_counts,
            evaluated_at=eval_now,
        )
