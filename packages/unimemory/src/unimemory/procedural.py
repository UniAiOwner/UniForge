"""
UniMemory Tier 5: Procedural Invariants & Cryptographic Human Authorization
===========================================================================
Manages durable invariants with provenance, authority tracking,
separated identity authentication vs authorization policy, replay protection,
and immutable approval audit events.
"""

from __future__ import annotations

import hashlib
import hmac
import os
import sqlite3
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from unimemory.db import (
    db_transaction,
    delete_fts_entry,
    get_db_connection,
    upsert_fts_entry,
)
from unimemory.exceptions import ProceduralAuthorizationError
from unimemory.models import ProceduralInvariant


def sign_approval_credential(
    secret: str,
    *,
    rule_id: str,
    approver_id: str,
    nonce: str,
) -> str:
    """Computes an HMAC-SHA256 approval signature bound to (rule_id, approver_id, nonce)."""
    if not secret:
        raise ProceduralAuthorizationError("Approval signing secret must be non-empty.")
    payload = f"{rule_id}|{approver_id.strip()}|{nonce.strip()}".encode()
    return hmac.new(secret.encode("utf-8"), payload, hashlib.sha256).hexdigest()


class ProceduralMemoryManager:

    def __init__(
        self,
        db_conn: sqlite3.Connection | None = None,
        authorized_approvers: set[str] | None = None,
        approval_secret: str | None = None,
        trusted_authenticator: Callable[[str, str, str], str | None] | None = None,
    ):
        self._conn = db_conn
        self._explicit_approvers = (
            {a.strip().lower() for a in authorized_approvers if a.strip()}
            if authorized_approvers is not None
            else None
        )
        self._explicit_secret = approval_secret
        self._trusted_authenticator = trusted_authenticator

    def _get_conn(self) -> sqlite3.Connection:
        if self._conn is not None:
            return self._conn
        return get_db_connection()

    def _resolve_authorized_approvers(self) -> set[str]:
        if self._explicit_approvers is not None:
            return self._explicit_approvers
        env_val = os.environ.get("UNIMEMORY_AUTHORIZED_APPROVERS", "").strip()
        if not env_val:
            return set()
        return {item.strip().lower() for item in env_val.split(",") if item.strip()}

    def _resolve_secret(self) -> str | None:
        if self._explicit_secret is not None:
            return self._explicit_secret
        val = os.environ.get("UNIMEMORY_APPROVAL_SECRET", "").strip()
        return val or None

    def revoke_approver(self, approver_id: str, reason: str = "policy_revocation") -> None:
        """Persists an approver revocation so previously authorized identities are denied."""
        clean = (approver_id or "").strip().lower()
        if not clean:
            raise ValueError("approver_id must be non-empty")
        conn = self._get_conn()
        with db_transaction(conn, immediate=True):
            conn.execute(
                """
                INSERT OR REPLACE INTO procedural_revoked_approvers (approver_id, revoked_reason, revoked_at)
                VALUES (?, ?, ?)
                """,
                (clean, reason, datetime.now(UTC).isoformat()),
            )

    def _authenticate_and_authorize(
        self,
        *,
        rule_id: str,
        claimed_approver_id: str,
        approval_token: str | None,
        nonce: str | None,
    ) -> tuple[str, str, str, str]:
        """
        1. Authenticates human identity via trusted authenticator or HMAC-SHA256 credential.
        2. Verifies authorization against explicit policy + revocation ledger.
        3. Enforces replay protection via unique nonce.
        Returns (authenticated_approver_id, auth_source, eff_nonce, signature_hash).
        """
        claimed = (claimed_approver_id or "").strip()
        if not claimed:
            raise ProceduralAuthorizationError("Missing approver identity.")

        authorized = self._resolve_authorized_approvers()
        if not authorized:
            raise ProceduralAuthorizationError(
                "Fail-closed: no authorized approvers policy configured (UNIMEMORY_AUTHORIZED_APPROVERS)."
            )

        if not approval_token or not approval_token.strip():
            raise ProceduralAuthorizationError("Missing cryptographic approval_token.")
        if not nonce or not nonce.strip():
            raise ProceduralAuthorizationError("Missing unique approval nonce for replay protection.")

        eff_nonce = nonce.strip()

        # Step 1: Identity Authentication (never trust raw claimed_approver_id string alone)
        if self._trusted_authenticator is not None:
            auth_identity = self._trusted_authenticator(rule_id, approval_token, eff_nonce)
            if not auth_identity or auth_identity.strip().lower() != claimed.lower():
                raise ProceduralAuthorizationError(
                    f"Trusted authenticator rejected identity '{claimed}'."
                )
            authenticated_id = auth_identity.strip()
            auth_source = "trusted_authenticator"
        else:
            secret = self._resolve_secret()
            if not secret:
                raise ProceduralAuthorizationError(
                    "Fail-closed: UNIMEMORY_APPROVAL_SECRET is not configured; cannot authenticate human approval."
                )
            expected_sig = sign_approval_credential(
                secret,
                rule_id=rule_id,
                approver_id=claimed,
                nonce=eff_nonce,
            )
            if not hmac.compare_digest(expected_sig, approval_token.strip()):
                raise ProceduralAuthorizationError("Invalid cryptographic approval_token signature.")
            authenticated_id = claimed
            auth_source = "hmac_sha256_credential"

        # Step 2: Authorization & Revocation Check
        if authenticated_id.lower() not in authorized:
            raise ProceduralAuthorizationError(
                f"Authenticated identity '{authenticated_id}' is not authorized to approve procedural invariants."
            )

        conn = self._get_conn()
        revoked = conn.execute(
            "SELECT 1 FROM procedural_revoked_approvers WHERE approver_id = ?",
            (authenticated_id.lower(),),
        ).fetchone()
        if revoked:
            raise ProceduralAuthorizationError(
                f"Approver '{authenticated_id}' authorization has been revoked."
            )

        # Step 3: Replay Detection
        replayed = conn.execute(
            "SELECT 1 FROM procedural_approval_audit WHERE nonce = ?",
            (eff_nonce,),
        ).fetchone()
        if replayed:
            raise ProceduralAuthorizationError(
                f"Approval replay detected: nonce '{eff_nonce}' has already been consumed."
            )

        sig_hash = hashlib.sha256(approval_token.strip().encode("utf-8")).hexdigest()[:24]
        return authenticated_id, auth_source, eff_nonce, sig_hash

    def register_invariant(
        self,
        *,
        category: str,
        title: str,
        rule_text: str,
        project_scope: str = "GLOBAL",
        authority: str = "agent",
        provenance: str = "system",
        impact_level: str = "MEDIUM",
        approved_by: str | None = None,
        rule_id: str | None = None,
    ) -> ProceduralInvariant:
        """
        Registers a procedural invariant.
        Direct approval bypass via approved_by is forbidden; HIGH-impact rules
        always enter PENDING_APPROVAL and require approve_invariant() with signed credentials.
        """
        if approved_by is not None:
            raise ProceduralAuthorizationError(
                "Direct approval via register_invariant(approved_by=...) is forbidden; use approve_invariant() with a signed credential."
            )

        conn = self._get_conn()
        now_str = datetime.now(UTC).isoformat()
        impact_norm = impact_level.strip().upper()
        status = "PENDING_APPROVAL" if impact_norm == "HIGH" else "ACTIVE"
        eff_id = rule_id or f"proc_{hashlib.sha256(f'{project_scope}:{category}:{title}'.encode()).hexdigest()[:12]}"

        with db_transaction(conn, immediate=True):
            conn.execute(
                """
                INSERT OR REPLACE INTO procedural_invariants (
                    rule_id, project_scope, category, title, rule_text,
                    authority, provenance, impact_level, status, approved_by, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    eff_id,
                    project_scope,
                    category,
                    title,
                    rule_text,
                    authority,
                    provenance,
                    impact_norm,
                    status,
                    None,
                    now_str,
                    now_str,
                ),
            )
            if status == "ACTIVE":
                upsert_fts_entry(
                    conn,
                    doc_id=eff_id,
                    tier_name="procedural",
                    entity_key=title,
                    content_text=f"[{category}] {title}: {rule_text}",
                    project=project_scope,
                )
            else:
                delete_fts_entry(conn, doc_id=eff_id, tier_name="procedural")

        return ProceduralInvariant(
            rule_id=eff_id,
            project_scope=project_scope,
            category=category,
            title=title,
            rule_text=rule_text,
            authority=authority,
            provenance=provenance,
            impact_level=impact_norm,
            status=status,
            approved_by=None,
            created_at=now_str,
            updated_at=now_str,
        )

    def approve_invariant(
        self,
        rule_id: str,
        approved_by: str,
        *,
        approval_token: str | None = None,
        nonce: str | None = None,
        provenance: str = "human_approval_gate",
    ) -> ProceduralInvariant | None:
        """
        Atomically (inside BEGIN IMMEDIATE) authenticates, authorizes, anti-replay checks,
        records an immutable audit event, and activates a PENDING_APPROVAL procedural invariant.
        """
        conn = self._get_conn()
        with db_transaction(conn, immediate=True):
            row = conn.execute(
                "SELECT * FROM procedural_invariants WHERE rule_id = ?",
                (rule_id,),
            ).fetchone()
            if not row:
                return None
            if row["status"] == "ACTIVE":
                raise ProceduralAuthorizationError(
                    f"Invariant '{rule_id}' is already ACTIVE; duplicate approval/replay rejected."
                )

            authenticated_id, auth_source, eff_nonce, sig_hash = self._authenticate_and_authorize(
                rule_id=rule_id,
                claimed_approver_id=approved_by,
                approval_token=approval_token,
                nonce=nonce,
            )

            now_str = datetime.now(UTC).isoformat()
            audit_id = f"aud_{hashlib.sha256(f'{rule_id}:{authenticated_id}:{eff_nonce}'.encode()).hexdigest()[:16]}"

            conn.execute(
                """
                INSERT INTO procedural_approval_audit (
                    audit_id, rule_id, approver_id, nonce, auth_source, provenance, signature_hash, approved_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (audit_id, rule_id, authenticated_id, eff_nonce, auth_source, provenance, sig_hash, now_str),
            )
            cur = conn.execute(
                """
                UPDATE procedural_invariants
                SET status = 'ACTIVE', approved_by = ?, authority = 'human', updated_at = ?
                WHERE rule_id = ? AND status = 'PENDING_APPROVAL'
                """,
                (authenticated_id, now_str, rule_id),
            )
            if cur.rowcount != 1:
                raise ProceduralAuthorizationError(
                    f"Concurrent state change prevented activating invariant '{rule_id}'."
                )
            upsert_fts_entry(
                conn,
                doc_id=rule_id,
                tier_name="procedural",
                entity_key=str(row["title"]),
                content_text=f"[{row['category']}] {row['title']}: {row['rule_text']}",
                project=str(row["project_scope"]),
            )
        return self.get_invariant(rule_id)

    def get_approval_audit_log(self, rule_id: str | None = None) -> list[dict[str, Any]]:
        """Returns immutable approval audit records."""
        conn = self._get_conn()
        if rule_id:
            rows = conn.execute(
                "SELECT * FROM procedural_approval_audit WHERE rule_id = ? ORDER BY approved_at ASC",
                (rule_id,),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM procedural_approval_audit ORDER BY approved_at ASC"
            ).fetchall()
        return [dict(r) for r in rows]

    def retire_invariant(self, rule_id: str) -> bool:
        """Retires a procedural invariant and removes it from active FTS5."""
        conn = self._get_conn()
        now_str = datetime.now(UTC).isoformat()
        with db_transaction(conn, immediate=True):
            cur = conn.execute(
                "UPDATE procedural_invariants SET status = 'RETIRED', updated_at = ? WHERE rule_id = ?",
                (now_str, rule_id),
            )
            delete_fts_entry(conn, doc_id=rule_id, tier_name="procedural")
            return cur.rowcount > 0

    @staticmethod
    def _row_to_model(r: sqlite3.Row) -> ProceduralInvariant:
        return ProceduralInvariant(
            rule_id=r["rule_id"],
            project_scope=r["project_scope"],
            category=r["category"],
            title=r["title"],
            rule_text=r["rule_text"],
            authority=r["authority"],
            provenance=r["provenance"],
            impact_level=r["impact_level"],
            status=r["status"],
            approved_by=r["approved_by"],
            created_at=str(r["created_at"]),
            updated_at=str(r["updated_at"]),
        )

    def get_invariant(self, rule_id: str) -> ProceduralInvariant | None:
        row = self._get_conn().execute(
            "SELECT * FROM procedural_invariants WHERE rule_id = ?",
            (rule_id,),
        ).fetchone()
        return self._row_to_model(row) if row else None

    def list_invariants(
        self,
        *,
        project_scope: str | None = None,
        status: str = "ACTIVE",
        category: str | None = None,
    ) -> list[ProceduralInvariant]:
        clauses = ["status = ?"]
        params: list[Any] = [status]
        if project_scope:
            clauses.append("(project_scope = ? OR project_scope = 'GLOBAL')")
            params.append(project_scope)
        if category:
            clauses.append("category = ?")
            params.append(category)
        rows = self._get_conn().execute(
            f"SELECT * FROM procedural_invariants WHERE {' AND '.join(clauses)} ORDER BY updated_at DESC, rule_id ASC",
            params,
        ).fetchall()
        return [self._row_to_model(r) for r in rows]
