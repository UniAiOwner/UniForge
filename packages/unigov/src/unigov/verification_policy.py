"""
UV-C3 Governance Verification Authority & Enforcement Policy Mapping.

Separates UniVerify's authoritative verification decision (`PASS|FAIL|INCOMPLETE|INVALID`)
from UniGov's governance enforcement action (`ALLOW|DENY|HOLD|ESCALATE`).
"""

from __future__ import annotations

from typing import Any, Literal

GovernanceAction = Literal["ALLOW", "DENY", "HOLD", "ESCALATE"]
VALID_DECISIONS = frozenset({"PASS", "FAIL", "INCOMPLETE", "INVALID"})


def map_decision_to_governance_action(
    decision: str,
    *,
    authorized: bool = True,
    policy_allows: bool = True,
) -> GovernanceAction:
    """
    Map an authoritative UniVerify decision to a UniGov governance action.
    - PASS is NOT automatic authorization: both `authorized` and `policy_allows` must hold.
    - FAIL -> DENY
    - INCOMPLETE -> HOLD
    - INVALID -> ESCALATE
    - Unknown decision -> raises ValueError (fail-closed)
    """
    if decision not in VALID_DECISIONS:
        raise ValueError(f"Unknown UniVerify decision rejected fail-closed: {decision!r}")
    if decision == "PASS":
        return "ALLOW" if (authorized and policy_allows) else "DENY"
    if decision == "FAIL":
        return "DENY"
    if decision == "INCOMPLETE":
        return "HOLD"
    return "ESCALATE"


def validate_univerify_response(
    response: dict[str, Any],
    *,
    expected_task_id: str,
) -> tuple[bool, list[str]]:
    """Reject malformed, untrusted, or mismatched UniVerify adapter responses."""
    errors: list[str] = []
    if not isinstance(response, dict):
        return False, ["Response must be a dictionary."]
    decision = response.get("decision_status")
    if decision not in VALID_DECISIONS:
        errors.append(f"UNKNOWN_DECISION: {decision!r}")
    verifier = response.get("verifier", "univerify")
    if verifier != "univerify":
        errors.append(f"UNTRUSTED_VERIFIER: {verifier!r}")
    if response.get("task_id") and response.get("task_id") != expected_task_id:
        errors.append(f"TASK_ID_MISMATCH: expected={expected_task_id}, got={response.get('task_id')}")
    if decision == "PASS" and not response.get("artifact_digest"):
        errors.append("MISSING_ARTIFACT_DIGEST")
    if decision == "PASS" and not response.get("evidence_digest"):
        errors.append("MISSING_EVIDENCE_DIGEST")
    return len(errors) == 0, errors
