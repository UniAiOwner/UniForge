"""Cryptographic provenance and UniGov approval verification helpers."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

PERMITTED_GLOBAL_CATEGORIES = frozenset({
    "ARCHITECTURAL_PATTERN",
    "DEPENDENCY_PATTERN",
    "INTEGRATION_PATTERN",
    "FAILURE_PATTERN",
    "VERIFICATION_STRATEGY",
    "GOVERNANCE_PATTERN",
    "PERFORMANCE_PATTERN",
})


class GlobalGovernanceError(PermissionError):
    """Raised when global sharing policy or human approval boundaries are violated."""


def aggregate_source_revision_from_connection(conn: sqlite3.Connection) -> str:
    """Compute a deterministic digest of approved patterns, contributions, and active policies."""
    patterns = conn.execute(
        """
        SELECT pattern_key, category, title, description, contributor_count,
               min_required_contributors, aggregation_revision, status
        FROM global_architectural_patterns
        WHERE status IN ('APPROVED','INDEXED')
        ORDER BY pattern_key ASC
        """
    ).fetchall()
    contributions = conn.execute(
        """
        SELECT contributor_digest, pattern_key, category, title, description,
               lifecycle_status, sanitization_passed, approved_by, approved_at,
               governance_approval_request_id, governance_operation_id, credential_sha256, key_id
        FROM global_intelligence_contributions
        WHERE lifecycle_status IN ('APPROVED','AGGREGATED','INDEXED')
        ORDER BY pattern_key ASC, contributor_digest ASC
        """
    ).fetchall()
    policies = conn.execute(
        """
        SELECT project_id, contributor_digest, retention_policy,
               governance_approval_request_id, governance_operation_id, credential_sha256, key_id
        FROM global_sharing_policies
        WHERE authorized = 1 AND withdrawn_at = ''
        ORDER BY project_id ASC
        """
    ).fetchall()
    active_digests = sorted(str(row["contributor_digest"]) for row in policies)
    payload = {
        "patterns": [dict(row) for row in patterns],
        "contributions": [dict(row) for row in contributions],
        "active_contributor_digests": active_digests,
    }
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    ).hexdigest()


def aggregate_approval_scope(
    aggregate_id: str,
    source_revision: str,
    *,
    decision: str = "APPROVE",
    approval_reference: str = "",
) -> dict[str, str]:
    """Construct canonical approval scope dictionary for an aggregate projection."""
    clean_aggregate = aggregate_id.strip()
    clean_revision = source_revision.strip()
    if not clean_aggregate or len(clean_aggregate) > 128 or not clean_revision:
        raise ValueError("aggregate_id and source_revision are required")
    scope = {
        "aggregate_id": clean_aggregate,
        "source_revision": clean_revision,
        "decision": decision,
    }
    if approval_reference:
        scope["approval_reference"] = approval_reference
    return scope


def aggregate_approval_operation_id(scope: dict[str, str], *, operation_type: str) -> str:
    """Compute deterministic operation identifier from canonical scope JSON."""
    canonical = json.dumps(scope, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    return f"global.aggregate.{operation_type.lower()}:{digest}"


def verify_unigov_approval_record(
    governance_db_path: Path | str,
    *,
    approval_request_id: str,
    operation_id: str,
    operation_type: str,
    scope: dict[str, str],
    now: datetime | None = None,
) -> dict[str, str]:
    """Verify persisted provenance produced by UniGov's cryptographic decision pipeline."""
    db_path = Path(governance_db_path)
    if db_path.is_symlink() or not db_path.is_file():
        raise GlobalGovernanceError("Trusted UniGov governance database is missing or unsafe")
    canonical_scope = json.dumps(scope, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    expected_scope_hash = hashlib.sha256(f"{operation_id}|{canonical_scope}".encode("utf-8")).hexdigest()
    ref_now = now or datetime.now(UTC)
    uri = f"{db_path.resolve().as_uri()}?mode=ro"
    try:
        conn = sqlite3.connect(uri, uri=True, timeout=5.0)
        conn.row_factory = sqlite3.Row
        try:
            row = conn.execute(
                "SELECT * FROM governance_human_approvals WHERE approval_request_id = ?",
                (approval_request_id,),
            ).fetchone()
            if row is None:
                raise GlobalGovernanceError("UniGov approval request not found")
            required = {
                "operation_id", "operation_type", "scope_hash", "scope_json", "human_status",
                "approver_id", "approver_role", "credential_id", "key_id",
                "authentication_method", "credential_sha256", "expires_at", "revoked_at",
            }
            if not required.issubset(row.keys()):
                raise GlobalGovernanceError("UniGov approval record lacks required credential provenance")
            if (
                row["operation_id"] != operation_id
                or row["operation_type"] != operation_type
                or row["scope_hash"] != expected_scope_hash
                or row["scope_json"] != canonical_scope
                or row["human_status"] != "HUMAN_APPROVED"
            ):
                raise GlobalGovernanceError("UniGov approval operation, scope or decision mismatch")
            if row["revoked_at"] not in (None, ""):
                raise GlobalGovernanceError("UniGov approval has been revoked")
            if not row["expires_at"]:
                raise GlobalGovernanceError("UniGov approval expiry is missing")
            expiry = datetime.fromisoformat(str(row["expires_at"]))
            if expiry.tzinfo is None:
                expiry = expiry.replace(tzinfo=UTC)
            if ref_now >= expiry:
                raise GlobalGovernanceError("UniGov approval has expired")
            actor_id = str(row["approver_id"] or "").strip()
            actor_role = str(row["approver_role"] or "").strip().lower()
            allowed_roles = {
                "founder", "human-operator", "security-reviewer", "release-approver", "maintainer"
            }
            forbidden = {
                "unigov-policy-engine", "policy-engine", "system", "auto", "bot",
                "agent", "pending-human-decision",
            }
            if not actor_id or actor_id.lower() in forbidden or actor_role not in allowed_roles:
                raise GlobalGovernanceError("UniGov approval principal or role is not authorized")
            credential_id = str(row["credential_id"] or "").strip()
            key_id = str(row["key_id"] or "").strip()
            credential_sha256 = str(row["credential_sha256"] or "").strip().lower()
            authentication_method = str(row["authentication_method"] or "").strip()
            if (
                not credential_id or not key_id or not authentication_method
                or len(credential_sha256) != 64
                or any(ch not in "0123456789abcdef" for ch in credential_sha256)
            ):
                raise GlobalGovernanceError("UniGov approval credential provenance is incomplete")
            nonce = conn.execute(
                "SELECT 1 FROM governance_consumed_nonces WHERE credential_id = ? AND approval_request_id = ?",
                (credential_id, approval_request_id),
            ).fetchone()
            if nonce is None:
                raise GlobalGovernanceError("UniGov approval credential nonce is not recorded")
            revoked = conn.execute(
                "SELECT 1 FROM governance_revoked_keys WHERE key_id = ? OR "
                "(principal_id IS NOT NULL AND LOWER(principal_id) = ?)",
                (key_id, actor_id.lower()),
            ).fetchone()
            if revoked is not None:
                raise GlobalGovernanceError("UniGov approval principal or key has been revoked")
            return {
                "actor_id": actor_id,
                "actor_role": actor_role,
                "credential_id": credential_id,
                "credential_sha256": credential_sha256,
                "key_id": key_id,
                "authentication_method": authentication_method,
                "expires_at": str(row["expires_at"]),
            }
        finally:
            conn.close()
    except sqlite3.Error as exc:
        raise GlobalGovernanceError(f"Cannot verify UniGov approval record: {exc}") from exc


def load_unigov_approval_scope(
    governance_db_path: Path | str, approval_request_id: str
) -> tuple[sqlite3.Row, dict[str, Any]]:
    """Read and parse a UniGov approval record and its JSON scope object."""
    path = Path(governance_db_path).expanduser()
    if path.is_symlink() or not path.is_file():
        raise GlobalGovernanceError("UniGov approval database is missing or unsafe")
    conn = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        row = conn.execute(
            "SELECT * FROM governance_human_approvals WHERE approval_request_id = ?",
            (approval_request_id,),
        ).fetchone()
    except sqlite3.Error as exc:
        raise GlobalGovernanceError("UniGov approval schema is unavailable") from exc
    finally:
        conn.close()
    if row is None:
        raise GlobalGovernanceError("UniGov approval request not found")
    try:
        scope = json.loads(str(row["scope_json"]))
    except (KeyError, TypeError, ValueError) as exc:
        raise GlobalGovernanceError("UniGov approval scope is invalid") from exc
    if not isinstance(scope, dict):
        raise GlobalGovernanceError("UniGov approval scope must be an object")
    return row, scope


def contribution_content_digest_from_row(row: sqlite3.Row) -> str:
    """Compute canonical SHA-256 content digest for a contribution database row."""
    content = {
        "contribution_id": str(row["contribution_id"]),
        "contributor_digest": str(row["contributor_digest"]),
        "pattern_key": str(row["pattern_key"]),
        "category": str(row["category"]),
        "title": str(row["title"]),
        "description": str(row["description"]),
        "sanitization_passed": bool(row["sanitization_passed"]),
        "rejection_reasons_json": str(row["rejection_reasons_json"] or "[]"),
        "audit_provenance_json": str(row["audit_provenance_json"] or "{}"),
    }
    return hashlib.sha256(
        json.dumps(content, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    ).hexdigest()


def verify_active_source_provenance(
    connect_fn: Callable[[], sqlite3.Connection],
    contributor_digest_fn: Callable[[str], str],
    governance_db_path: Path | str,
) -> bool:
    """Verify every currently admitted consent and indexed contribution against live UniGov state."""
    try:
        with connect_fn() as conn:
            policies = conn.execute(
                "SELECT * FROM global_sharing_policies WHERE authorized = 1 AND withdrawn_at = ''"
            ).fetchall()
            contributions = conn.execute(
                """
                SELECT * FROM global_intelligence_contributions
                WHERE lifecycle_status IN ('APPROVED','AGGREGATED','INDEXED')
                """
            ).fetchall()

        policy_columns = {
            "governance_approval_request_id", "governance_operation_id",
            "credential_sha256", "key_id", "contributor_digest",
        }
        contribution_columns = {
            "governance_approval_request_id", "governance_operation_id",
            "credential_sha256", "key_id",
        }
        if policies and not policy_columns.issubset(policies[0].keys()):
            return False
        if contributions and not contribution_columns.issubset(contributions[0].keys()):
            return False

        for policy in policies:
            request_id = str(policy["governance_approval_request_id"] or "")
            operation_id = str(policy["governance_operation_id"] or "")
            if not request_id or not operation_id:
                return False
            row, scope = load_unigov_approval_scope(governance_db_path, request_id)
            if (
                str(row["operation_type"]) != "GLOBAL_PROJECT_SHARING_AUTHORIZE"
                or scope.get("project_id") != str(policy["project_id"])
                or scope.get("decision") != "AUTHORIZE"
                or scope.get("retention_policy") != str(policy["retention_policy"])
                or scope.get("current_policy_digest") is None
                or str(policy["contributor_digest"]) != contributor_digest_fn(str(policy["project_id"]))
            ):
                return False
            expected_operation_id = aggregate_approval_operation_id(
                scope, operation_type="GLOBAL_PROJECT_SHARING_AUTHORIZE"
            )
            if operation_id != expected_operation_id:
                return False
            provenance = verify_unigov_approval_record(
                governance_db_path,
                approval_request_id=request_id,
                operation_id=operation_id,
                operation_type="GLOBAL_PROJECT_SHARING_AUTHORIZE",
                scope=scope,
            )
            if (
                not str(policy["authorized_at"]).strip()
                or provenance["actor_id"] != str(policy["authorized_by"])
                or provenance["credential_sha256"] != str(policy["credential_sha256"])
                or provenance["key_id"] != str(policy["key_id"])
            ):
                return False

        for contribution in contributions:
            request_id = str(contribution["governance_approval_request_id"] or "")
            operation_id = str(contribution["governance_operation_id"] or "")
            if not request_id or not operation_id:
                return False
            row, scope = load_unigov_approval_scope(governance_db_path, request_id)
            if (
                str(row["operation_type"]) != "GLOBAL_CONTRIBUTION_APPROVAL"
                or scope.get("contribution_id") != str(contribution["contribution_id"])
                or scope.get("contributor_digest") != str(contribution["contributor_digest"])
                or scope.get("pattern_key") != str(contribution["pattern_key"])
                or scope.get("decision") != "APPROVE"
                or scope.get("lifecycle_status") != "VALIDATED"
                or scope.get("content_digest") != contribution_content_digest_from_row(contribution)
            ):
                return False
            expected_operation_id = aggregate_approval_operation_id(
                scope, operation_type="GLOBAL_CONTRIBUTION_APPROVAL"
            )
            if operation_id != expected_operation_id:
                return False
            provenance = verify_unigov_approval_record(
                governance_db_path,
                approval_request_id=request_id,
                operation_id=operation_id,
                operation_type="GLOBAL_CONTRIBUTION_APPROVAL",
                scope=scope,
            )
            if (
                not str(contribution["approved_at"]).strip()
                or not bool(contribution["sanitization_passed"])
                or provenance["actor_id"] != str(contribution["approved_by"])
                or provenance["credential_sha256"] != str(contribution["credential_sha256"])
                or provenance["key_id"] != str(contribution["key_id"])
            ):
                return False
            with connect_fn() as conn:
                active_policy = conn.execute(
                    """
                    SELECT 1 FROM global_sharing_policies
                    WHERE contributor_digest = ? AND authorized = 1 AND withdrawn_at = ''
                      AND governance_approval_request_id != ''
                    LIMIT 1
                    """,
                    (str(contribution["contributor_digest"]),),
                ).fetchone()
            if active_policy is None:
                return False
        return True
    except (GlobalGovernanceError, sqlite3.Error, OSError, ValueError, KeyError):
        return False
