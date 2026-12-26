"""UPIS Proposal Lifecycle FSM, Governance Exceptions & UniGov Decision Verification."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import UTC, datetime
from pathlib import Path

ProposalLifecycleStatus = str

ALLOWED_PROPOSAL_TRANSITIONS: dict[str, set[str]] = {
    "DETECTED": {"ANALYZED"},
    "ANALYZED": {"VALIDATED"},
    "VALIDATED": {"PENDING_APPROVAL"},
    "PENDING_APPROVAL": {"APPROVED", "REJECTED", "DEFERRED"},
    "DEFERRED": {"PENDING_APPROVAL"},
    "APPROVED": {"INTEGRATED"},
    "INTEGRATED": {"INDEXED"},
    "REJECTED": set(),
    "INDEXED": set(),
}

AUTHORIZED_HUMAN_ACTOR_TYPES = frozenset({"human", "governor", "founder"})


class InvalidProposalTransitionError(ValueError):
    """Raised on illegal proposal FSM state transition."""


class ApprovalGovernanceError(PermissionError):
    """Raised when an unauthorized actor (e.g. agent) attempts a governance decision."""


class ProposalIntegrationError(RuntimeError):
    """Raised when proposal preconditions fail during atomic integration."""


def _verify_unigov_proposal_decision(
    governance_db_path: Path | str,
    *,
    approval_request_id: str,
    operation_id: str,
    scope: dict[str, str],
) -> dict[str, str]:
    """Verify persisted UniGov Ed25519 HUMAN_APPROVED decision without importing unigov."""
    db_path = Path(governance_db_path)
    if db_path.is_symlink() or not db_path.is_file():
        raise ApprovalGovernanceError("Trusted UniGov governance database is missing or unsafe.")
    canonical_scope = json.dumps(scope, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    expected_scope_hash = hashlib.sha256(f"{operation_id}|{canonical_scope}".encode("utf-8")).hexdigest()
    now = datetime.now(UTC)
    conn = sqlite3.connect(f"{db_path.resolve().as_uri()}?mode=ro", uri=True, timeout=5.0)
    conn.row_factory = sqlite3.Row
    try:
        try:
            row = conn.execute(
                "SELECT * FROM governance_human_approvals WHERE approval_request_id = ?",
                (approval_request_id,),
            ).fetchone()
        except sqlite3.OperationalError as exc:
            raise ApprovalGovernanceError("Trusted UniGov governance approval table is missing.") from exc
        if row is None:
            raise ApprovalGovernanceError("UniGov approval request not found.")
        if row["revoked_at"] not in (None, ""):
            raise ApprovalGovernanceError("UniGov approval has been revoked.")
        if (
            row["operation_id"] != operation_id
            or row["operation_type"] != "UPIS_PROPOSAL_DECISION"
            or row["scope_hash"] != expected_scope_hash
            or row["scope_json"] != canonical_scope
            or row["human_status"] != "HUMAN_APPROVED"
        ):
            raise ApprovalGovernanceError("UniGov approval operation, scope, or decision mismatch.")
        if not row["expires_at"]:
            raise ApprovalGovernanceError("UniGov approval expiry is missing.")
        expiry = datetime.fromisoformat(str(row["expires_at"]))
        if expiry.tzinfo is None:
            expiry = expiry.replace(tzinfo=UTC)
        if now >= expiry:
            raise ApprovalGovernanceError("UniGov approval has expired.")
        actor_id = str(row["approver_id"] or "").strip()
        actor_role = str(row["approver_role"] or "").strip().lower()
        allowed_roles = {"founder", "human-operator", "security-reviewer", "release-approver", "maintainer"}
        forbidden = {"unigov-policy-engine", "policy-engine", "system", "auto", "bot", "agent", "local-operator"}
        if (
            not actor_id
            or actor_id.lower() in forbidden
            or actor_id.lower().startswith(("agent:", "agent-", "adapter:", "system:", "um-pie", "upis-", "bot:"))
            or actor_role not in allowed_roles
        ):
            raise ApprovalGovernanceError("UniGov approval lacks an authorized human/founder role.")
        cred_id = str(row["credential_id"] or "").strip()
        key_id = str(row["key_id"] or "").strip()
        auth_method = str(row["authentication_method"] or "").strip()
        cred_sha = str(row["credential_sha256"] or "").strip()
        if not cred_id or not key_id or not auth_method or not cred_sha:
            raise ApprovalGovernanceError("UniGov approval lacks cryptographic credential provenance.")
        has_nonces = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='governance_consumed_nonces'"
        ).fetchone()
        if has_nonces:
            nonce_row = conn.execute(
                "SELECT 1 FROM governance_consumed_nonces WHERE approval_request_id = ?",
                (approval_request_id,),
            ).fetchone()
            if nonce_row is None:
                raise ApprovalGovernanceError("UniGov approval credential nonce is not recorded as consumed.")
        has_revoked = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='governance_revoked_keys'"
        ).fetchone()
        if has_revoked:
            rev = conn.execute(
                "SELECT 1 FROM governance_revoked_keys WHERE key_id = ? OR principal_id = ?",
                (key_id, actor_id),
            ).fetchone()
            if rev is not None:
                raise ApprovalGovernanceError("UniGov approving principal or key has been revoked.")
        has_keys = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='governance_trusted_keys'"
        ).fetchone()
        if has_keys:
            krow = conn.execute(
                "SELECT status FROM governance_trusted_keys WHERE key_id = ?",
                (key_id,),
            ).fetchone()
            if krow is not None and str(krow["status"]).upper() != "ACTIVE":
                raise ApprovalGovernanceError(f"UniGov signing key '{key_id}' is not ACTIVE.")
        return {
            "actor_id": actor_id,
            "actor_role": actor_role,
            "credential_sha256": cred_sha,
            "key_id": key_id,
            "operation_id": operation_id,
        }
    finally:
        conn.close()


def upis_proposal_approval_scope(
    proposal_id: str,
    project_scope: str,
    proposal_revision: int,
    content_hash: str,
    decision: str = "APPROVED",
) -> dict[str, str]:
    return {
        "proposal_id": proposal_id.strip(),
        "project_scope": project_scope.strip(),
        "proposal_revision": str(int(proposal_revision)),
        "content_hash": content_hash.strip(),
        "decision": decision.strip().upper(),
    }


def upis_proposal_operation_id(scope: dict[str, str], operation_type: str = "UPIS_PROPOSAL_DECISION") -> str:
    canonical = json.dumps(scope, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(f"{operation_type}|{canonical}".encode("utf-8")).hexdigest()


def _source_id(project_scope: str, relative_path: str) -> str:
    return f"src-{hashlib.sha256(f'{project_scope}|{relative_path}'.encode()).hexdigest()[:16]}"


def _deterministic_knowledge_id(
    project_scope: str,
    source_id: str,
    entity_type: str,
    canonical_name: str,
    revision: int,
) -> str:
    raw = f"{project_scope}|{source_id}|{entity_type}|{canonical_name.lower()}|r{revision}"
    return f"pk-{hashlib.sha256(raw.encode()).hexdigest()[:16]}"


def _confine_relative_path(project_root: Path, relative_path: str) -> Path:
    root = project_root.resolve()
    candidate = (root / relative_path).resolve()
    if candidate.is_symlink():
        raise PermissionError(f"Symlink escape denied: {relative_path}")
    try:
        candidate.relative_to(root)
    except ValueError as exc:
        raise PermissionError(f"Path outside confined root: {relative_path}") from exc
    if not candidate.exists() or not candidate.is_file():
        raise FileNotFoundError(f"Source file not found: {candidate}")
    return candidate


