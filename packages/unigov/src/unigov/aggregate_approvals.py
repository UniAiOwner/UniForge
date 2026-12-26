"""UniGov orchestration for authenticated GlobalIntelligence aggregate approvals.

The module reuses UniGov's existing trusted-principal credential pipeline. It does not
create a second identity store or accept actor labels as evidence of human authorization.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from unigov._pillar_ports import resolve_pillar_symbol
from unigov.governance_approvals import create_approval_request


APPROVE_OPERATION = "GLOBAL_AGGREGATE_PROJECTION"
REVOKE_OPERATION = "GLOBAL_AGGREGATE_PROJECTION_REVOKE"


def request_global_aggregate_projection_approval(
    governance_db_path: Path | str,
    global_layer: Any,
    *,
    aggregate_id: str,
) -> dict[str, Any]:
    """Create a UniGov request bound to the exact current aggregate and consent revision."""
    if global_layer.read_only:
        raise PermissionError("aggregate approval requests require a writable GlobalIntelligenceLayer")
    revision = global_layer.get_aggregate_source_revision()
    scope = global_layer.aggregate_approval_scope(aggregate_id, revision)
    operation_id = global_layer.aggregate_approval_operation_id(
        scope,
        operation_type=APPROVE_OPERATION,
    )
    return create_approval_request(
        Path(governance_db_path),
        operation_id=operation_id,
        operation_type=APPROVE_OPERATION,
        scope=scope,
        evidence_refs=[f"global-intelligence-revision:{revision}"],
        policy_context={
            "aggregate_id": aggregate_id,
            "source_revision": revision,
            "authorization_domain": "UM-GIF",
        },
    )


def finalize_global_aggregate_projection_approval(
    governance_db_path: Path | str,
    global_layer: Any,
    *,
    approval_request_id: str,
) -> str:
    """Finalize only after the existing UniGov interactive approval flow records HUMAN_APPROVED."""
    request_id = approval_request_id.strip()
    if not request_id:
        raise ValueError("approval_request_id is required")
    from unigov.governance_approvals import verify_governance_decision_in_db

    import sqlite3

    conn = sqlite3.connect(f"file:{Path(governance_db_path).resolve()}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        row = conn.execute(
            "SELECT operation_id, scope_json FROM governance_human_approvals WHERE approval_request_id = ?",
            (request_id,),
        ).fetchone()
    finally:
        conn.close()
    if row is None:
        raise ValueError("UniGov aggregate approval request not found")
    import json

    scope = json.loads(row["scope_json"])
    valid, reason, _metadata = verify_governance_decision_in_db(
        Path(governance_db_path),
        decision_id=request_id,
        operation_id=str(row["operation_id"]),
        expected_scope=scope,
        require_human_approval=True,
    )
    if not valid:
        raise PermissionError(f"UniGov aggregate approval is not valid: {reason}")
    return global_layer.approve_aggregate_projection(
        aggregate_id=str(scope["aggregate_id"]),
        expected_source_revision=str(scope["source_revision"]),
        governance_db_path=governance_db_path,
        approval_request_id=request_id,
    )


def request_global_aggregate_projection_revocation(
    governance_db_path: Path | str,
    global_layer: Any,
    *,
    approval_reference: str,
) -> dict[str, Any]:
    """Create a separately authenticated UniGov request to revoke an aggregate approval."""
    if global_layer.read_only:
        raise PermissionError("aggregate revocation requests require a writable GlobalIntelligenceLayer")
    with global_layer._connect() as conn:
        row = conn.execute(
            "SELECT aggregate_id, source_revision, decision FROM global_aggregate_approvals WHERE approval_reference = ?",
            (approval_reference,),
        ).fetchone()
    if row is None:
        raise KeyError(f"Aggregate approval '{approval_reference}' not found")
    if str(row["decision"]) == "REVOKED":
        raise ValueError("aggregate approval is already revoked")
    scope = global_layer.aggregate_approval_scope(
        str(row["aggregate_id"]),
        str(row["source_revision"]),
        decision="REVOKE",
        approval_reference=approval_reference,
    )
    operation_id = global_layer.aggregate_approval_operation_id(
        scope,
        operation_type=REVOKE_OPERATION,
    )
    return create_approval_request(
        Path(governance_db_path),
        operation_id=operation_id,
        operation_type=REVOKE_OPERATION,
        scope=scope,
        evidence_refs=[f"aggregate-approval:{approval_reference}"],
        policy_context={
            "aggregate_id": str(row["aggregate_id"]),
            "approval_reference": approval_reference,
            "source_revision": str(row["source_revision"]),
            "authorization_domain": "UM-GIF",
        },
    )


def finalize_global_aggregate_projection_revocation(
    governance_db_path: Path | str,
    global_layer: Any,
    *,
    approval_reference: str,
    revocation_request_id: str,
) -> None:
    """Apply revocation only after a separately authenticated UniGov HUMAN_APPROVED decision."""
    global_layer.revoke_aggregate_projection_approval(
        approval_reference=approval_reference,
        governance_db_path=governance_db_path,
        revocation_request_id=revocation_request_id,
    )


SHARING_AUTHORIZE_OPERATION = "GLOBAL_PROJECT_SHARING_AUTHORIZE"
SHARING_WITHDRAW_OPERATION = "GLOBAL_PROJECT_SHARING_WITHDRAW"
CONTRIBUTION_APPROVE_OPERATION = "GLOBAL_CONTRIBUTION_APPROVAL"


def request_project_sharing_authorization(
    governance_db_path: Path | str,
    global_layer: Any,
    *,
    project_id: str,
    retention_policy: str = "REVOKE_UNPUBLISHED_AND_DECREMENT",
) -> dict[str, Any]:
    if global_layer.read_only:
        raise PermissionError("UniGov aggregate approval requests require a writable GlobalIntelligenceLayer")
    """Create a human approval request for project-level GlobalIntelligence sharing consent."""
    scope = global_layer.project_sharing_scope(
        project_id, decision="AUTHORIZE", retention_policy=retention_policy
    )
    operation_id = global_layer.aggregate_approval_operation_id(
        scope, operation_type=SHARING_AUTHORIZE_OPERATION
    )
    return create_approval_request(
        Path(governance_db_path),
        operation_id=operation_id,
        operation_type=SHARING_AUTHORIZE_OPERATION,
        scope=scope,
        evidence_refs=[f"project-sharing-consent:{project_id}"],
        policy_context={"authorization_domain": "UM-GIF", "decision": "AUTHORIZE"},
    )


def finalize_project_sharing_authorization(
    governance_db_path: Path | str,
    global_layer: Any,
    *,
    project_id: str,
    approval_request_id: str,
    retention_policy: str = "REVOKE_UNPUBLISHED_AND_DECREMENT",
):
    """Apply sharing consent only after UniGov records a verified human approval."""
    return global_layer.authorize_project_sharing(
        project_id=project_id,
        governance_db_path=governance_db_path,
        approval_request_id=approval_request_id,
        retention_policy=retention_policy,
    )


def request_project_sharing_withdrawal(
    governance_db_path: Path | str,
    global_layer: Any,
    *,
    project_id: str,
) -> dict[str, Any]:
    if global_layer.read_only:
        raise PermissionError("UniGov aggregate approval requests require a writable GlobalIntelligenceLayer")
    """Create a separately authenticated request to withdraw project sharing consent."""
    scope = global_layer.project_sharing_scope(
        project_id,
        decision="WITHDRAW",
        retention_policy="REVOKE_UNPUBLISHED_AND_DECREMENT",
    )
    operation_id = global_layer.aggregate_approval_operation_id(
        scope, operation_type=SHARING_WITHDRAW_OPERATION
    )
    return create_approval_request(
        Path(governance_db_path),
        operation_id=operation_id,
        operation_type=SHARING_WITHDRAW_OPERATION,
        scope=scope,
        evidence_refs=[f"project-sharing-withdrawal:{project_id}"],
        policy_context={"authorization_domain": "UM-GIF", "decision": "WITHDRAW"},
    )


def finalize_project_sharing_withdrawal(
    governance_db_path: Path | str,
    global_layer: Any,
    *,
    project_id: str,
    approval_request_id: str,
) -> dict[str, Any]:
    """Apply consent withdrawal only after UniGov records a verified human approval."""
    return global_layer.withdraw_project_sharing(
        project_id=project_id,
        governance_db_path=governance_db_path,
        approval_request_id=approval_request_id,
    )


def request_global_contribution_approval(
    governance_db_path: Path | str,
    global_layer: Any,
    *,
    contribution_id: str,
) -> dict[str, Any]:
    if global_layer.read_only:
        raise PermissionError("UniGov aggregate approval requests require a writable GlobalIntelligenceLayer")
    """Create a human approval request bound to immutable contribution content and lifecycle."""
    scope = global_layer.contribution_approval_scope(contribution_id)
    operation_id = global_layer.aggregate_approval_operation_id(
        scope, operation_type=CONTRIBUTION_APPROVE_OPERATION
    )
    return create_approval_request(
        Path(governance_db_path),
        operation_id=operation_id,
        operation_type=CONTRIBUTION_APPROVE_OPERATION,
        scope=scope,
        evidence_refs=[f"global-contribution:{contribution_id}"],
        policy_context={"authorization_domain": "UM-GIF", "decision": "APPROVE"},
    )


def finalize_global_contribution_approval(
    governance_db_path: Path | str,
    global_layer: Any,
    *,
    contribution_id: str,
    approval_request_id: str,
):
    """Approve/aggregate a contribution only after its UniGov human decision is verified."""
    return global_layer.approve_and_aggregate(
        contribution_id=contribution_id,
        governance_db_path=governance_db_path,
        approval_request_id=approval_request_id,
    )


UPIS_PROPOSAL_OPERATION = "UPIS_PROPOSAL_DECISION"


def request_upis_proposal_approval(
    governance_db_path: Path | str,
    *,
    proposal_id: str,
    project_scope: str,
    proposal_revision: int,
    content_hash: str,
    decision: str = "APPROVED",
) -> dict[str, Any]:
    """Create a UniGov request bound to a specific UPIS proposal revision and content hash."""
    upis_proposal_approval_scope = resolve_pillar_symbol(
        "unimemory.project_intelligence.proposals",
        "upis_proposal_approval_scope",
    )
    upis_proposal_operation_id = resolve_pillar_symbol(
        "unimemory.project_intelligence.proposals",
        "upis_proposal_operation_id",
    )

    scope = upis_proposal_approval_scope(
        proposal_id,
        project_scope,
        proposal_revision,
        content_hash,
        decision=decision,
    )
    operation_id = upis_proposal_operation_id(scope, operation_type=UPIS_PROPOSAL_OPERATION)
    return create_approval_request(
        Path(governance_db_path),
        operation_id=operation_id,
        operation_type=UPIS_PROPOSAL_OPERATION,
        scope=scope,
        evidence_refs=[f"upis-proposal:{project_scope}:{proposal_id}:rev{proposal_revision}"],
        policy_context={
            "proposal_id": proposal_id,
            "project_scope": project_scope,
            "proposal_revision": str(proposal_revision),
            "authorization_domain": "UM-GIF-UPIS",
        },
    )


def finalize_upis_proposal_approval(
    governance_db_path: Path | str,
    proposal_manager: Any,
    *,
    proposal_id: str,
    project_scope: str,
    approval_request_id: str,
    decision: str = "APPROVED",
    rationale: str = "",
) -> dict[str, Any]:
    """Approve/decide a UPIS proposal only after UniGov's Ed25519 HUMAN_APPROVED decision is verified."""
    return proposal_manager.approve_with_unigov(
        proposal_id=proposal_id,
        project_scope=project_scope,
        governance_db_path=governance_db_path,
        approval_request_id=approval_request_id,
        decision=decision,
        rationale=rationale,
    )
