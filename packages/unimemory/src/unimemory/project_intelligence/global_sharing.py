"""Opt-in sharing policy & PII/secret sanitization mixin for GlobalIntelligenceLayer."""

from __future__ import annotations
import hashlib
import json
import re
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from unimemory.models import (
    GlobalSharingPolicy,
)
from unimemory.project_intelligence.proposals import (
    AUTHORIZED_HUMAN_ACTOR_TYPES,
    ApprovalGovernanceError,
)
from unimemory.project_intelligence.registry import validate_project_id
from unimemory.project_intelligence.global_approvals import GlobalGovernanceError

PERMITTED_GLOBAL_CATEGORIES = frozenset({
    "ARCHITECTURAL_PATTERN",
    "DEPENDENCY_PATTERN",
    "INTEGRATION_PATTERN",
    "FAILURE_PATTERN",
    "VERIFICATION_STRATEGY",
    "GOVERNANCE_PATTERN",
    "PERFORMANCE_PATTERN",
})
_SECRET_PATTERNS = re.compile(
    r"(?i)(api[_-]?key|secret|password|passwd|private\s+key|bearer\s+[a-z0-9._-]+|"
    + r"sk-[a-z0-9]{8,}|gh"
    + r"p_[a-z0-9]{8,}|aiza[a-z0-9_-]{8,})"
)
_PATH_PATTERN = re.compile(
    r"(?:[A-Za-z]:\\|/(?:home|usr|var|etc|tmp|media|opt|src|packages|tests)/|"
    r"\b[\w.-]+/[\w.-]+|\b[\w.-]+\.(?:py|kt|kts|rs|ts|tsx|js|sql|db|md|json|yaml|yml)\b)"
)
_CODE_PATTERN = re.compile(r"\b(?:def\s+\w+\(|class\s+\w+[:(]|import\s+\w+|SELECT\s+.+\s+FROM\s+|CREATE\s+TABLE)\b")
_EMAIL_IP_PATTERN = re.compile(r"(?:[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}|\b(?:\d{1,3}\.){3}\d{1,3}\b)")
_INTERNAL_ID_OR_HASH_PATTERN = re.compile(
    r"\b(?:evt_[a-f0-9]{6,}|prop-[a-f0-9]{6,}|kn-[a-f0-9]{6,}|src-[a-f0-9]{6,}|gcontrib-[a-f0-9]{6,}|[a-f0-9]{32,64})\b"
)


class GlobalSharingMixin:
    def _contributor_digest(self, project_id: str) -> str:
        try:
            with self._connect() as conn:
                salt_row = conn.execute(
                    "SELECT value FROM global_layer_meta WHERE key = 'digest_salt'"
                ).fetchone()
                salt = str(salt_row["value"]) if salt_row else "fallback"
        except sqlite3.Error:
            # Legacy/read-only databases without the metadata table are never trusted
            # for consent; the fallback digest will not match a verified policy row.
            salt = "fallback"
        return hashlib.sha256(f"{salt}|{project_id}".encode("utf-8")).hexdigest()[:24]

    def _validate_human_actor(self, actor_id: str, actor_type: str) -> str:
        norm_type = actor_type.strip().lower()
        clean = actor_id.strip()
        if (
            norm_type not in AUTHORIZED_HUMAN_ACTOR_TYPES
            or not clean
            or clean.lower().startswith(("agent:", "agent-", "adapter:", "system:", "um-pie", "upis-", "bot:"))
        ):
            raise ApprovalGovernanceError(
                f"Actor '{actor_id}' ({actor_type}) cannot authorize global intelligence actions."
            )
        return clean

    @staticmethod
    def _sharing_scope_from_connection(
        conn: sqlite3.Connection,
        project_id: str,
        *,
        decision: str,
        retention_policy: str,
    ) -> dict[str, str]:
        row = conn.execute(
            """
            SELECT project_id, authorized, authorized_by, authorized_at,
                   withdrawn_at, retention_policy, contributor_digest,
                   governance_approval_request_id, governance_operation_id,
                   credential_sha256, key_id
            FROM global_sharing_policies WHERE project_id = ?
            """,
            (project_id,),
        ).fetchone()
        current_state = (
            {
                "project_id": str(row["project_id"]),
                "authorized": bool(row["authorized"]),
                "authorized_by": str(row["authorized_by"] or ""),
                "authorized_at": str(row["authorized_at"] or ""),
                "withdrawn_at": str(row["withdrawn_at"] or ""),
                "retention_policy": str(row["retention_policy"] or ""),
                "contributor_digest": str(row["contributor_digest"] or ""),
                "governance_approval_request_id": str(row["governance_approval_request_id"] or ""),
                "governance_operation_id": str(row["governance_operation_id"] or ""),
                "credential_sha256": str(row["credential_sha256"] or ""),
                "key_id": str(row["key_id"] or ""),
            }
            if row
            else {
                "project_id": project_id,
                "authorized": False,
                "authorized_by": "",
                "authorized_at": "",
                "withdrawn_at": "",
                "retention_policy": "",
                "contributor_digest": "",
                "governance_approval_request_id": "",
                "governance_operation_id": "",
                "credential_sha256": "",
                "key_id": "",
            }
        )
        current_digest = hashlib.sha256(
            json.dumps(current_state, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest()
        return {
            "project_id": project_id,
            "decision": decision,
            "current_policy_digest": current_digest,
            "retention_policy": retention_policy,
        }

    def project_sharing_scope(
        self,
        project_id: str,
        *,
        decision: str,
        retention_policy: str = "REVOKE_UNPUBLISHED_AND_DECREMENT",
    ) -> dict[str, str]:
        pid = validate_project_id(project_id)
        if decision not in {"AUTHORIZE", "WITHDRAW"}:
            raise ValueError("sharing decision must be AUTHORIZE or WITHDRAW")
        with self._connect() as conn:
            return self._sharing_scope_from_connection(
                conn, pid, decision=decision, retention_policy=retention_policy
            )

    def authorize_project_sharing(
        self,
        *,
        project_id: str,
        governance_db_path: Path | str,
        approval_request_id: str,
        retention_policy: str = "REVOKE_UNPUBLISHED_AND_DECREMENT",
    ) -> GlobalSharingPolicy:
        if self.read_only:
            raise GlobalGovernanceError("Cannot authorize project sharing from a read-only GlobalIntelligenceLayer")
        pid = validate_project_id(project_id)
        scope = self.project_sharing_scope(
            pid, decision="AUTHORIZE", retention_policy=retention_policy
        )
        operation_id = self.aggregate_approval_operation_id(
            scope, operation_type="GLOBAL_PROJECT_SHARING_AUTHORIZE"
        )
        provenance = self._verify_unigov_approval_record(
            governance_db_path,
            approval_request_id=approval_request_id,
            operation_id=operation_id,
            operation_type="GLOBAL_PROJECT_SHARING_AUTHORIZE",
            scope=scope,
        )
        now = datetime.now(UTC).isoformat()
        contributor_digest = self._contributor_digest(pid)
        with self._connect() as conn:
            if scope != self._sharing_scope_from_connection(
                conn, pid, decision="AUTHORIZE", retention_policy=retention_policy
            ):
                raise GlobalGovernanceError("Project sharing policy changed after UniGov approval request")
            conn.execute(
                """
                INSERT INTO global_sharing_policies (
                    project_id, authorized, authorized_by, authorized_at, withdrawn_at, retention_policy,
                    contributor_digest, governance_approval_request_id, governance_operation_id,
                    credential_sha256, key_id
                ) VALUES (?, 1, ?, ?, '', ?, ?, ?, ?, ?, ?)
                ON CONFLICT(project_id) DO UPDATE SET
                    authorized = 1,
                    authorized_by = excluded.authorized_by,
                    authorized_at = excluded.authorized_at,
                    withdrawn_at = '',
                    retention_policy = excluded.retention_policy,
                    contributor_digest = excluded.contributor_digest,
                    governance_approval_request_id = excluded.governance_approval_request_id,
                    governance_operation_id = excluded.governance_operation_id,
                    credential_sha256 = excluded.credential_sha256,
                    key_id = excluded.key_id
                """,
                (
                    pid, provenance["actor_id"], now, retention_policy,
                    contributor_digest, approval_request_id, operation_id,
                    provenance["credential_sha256"], provenance["key_id"],
                ),
            )
            conn.commit()
        return self.get_sharing_policy(pid)

    def withdraw_project_sharing(
        self,
        *,
        project_id: str,
        governance_db_path: Path | str,
        approval_request_id: str,
    ) -> dict[str, Any]:
        if self.read_only:
            raise GlobalGovernanceError("Cannot withdraw project sharing from a read-only GlobalIntelligenceLayer")
        pid = validate_project_id(project_id)
        scope = self.project_sharing_scope(
            pid, decision="WITHDRAW", retention_policy="REVOKE_UNPUBLISHED_AND_DECREMENT"
        )
        operation_id = self.aggregate_approval_operation_id(
            scope, operation_type="GLOBAL_PROJECT_SHARING_WITHDRAW"
        )
        provenance = self._verify_unigov_approval_record(
            governance_db_path,
            approval_request_id=approval_request_id,
            operation_id=operation_id,
            operation_type="GLOBAL_PROJECT_SHARING_WITHDRAW",
            scope=scope,
        )
        now = datetime.now(UTC).isoformat()
        digest = self._contributor_digest(pid)

        with self._connect() as conn:
            if scope != self._sharing_scope_from_connection(
                conn, pid, decision="WITHDRAW",
                retention_policy="REVOKE_UNPUBLISHED_AND_DECREMENT",
            ):
                raise GlobalGovernanceError("Project sharing policy changed after UniGov withdrawal request")
            conn.execute(
                """
                INSERT INTO global_sharing_policies (
                    project_id, authorized, authorized_by, authorized_at, withdrawn_at, retention_policy,
                    contributor_digest, governance_approval_request_id, governance_operation_id,
                    credential_sha256, key_id
                ) VALUES (?, 0, ?, '', ?, 'REVOKE_UNPUBLISHED_AND_DECREMENT', ?, ?, ?, ?, ?)
                ON CONFLICT(project_id) DO UPDATE SET
                    authorized = 0,
                    withdrawn_at = excluded.withdrawn_at,
                    governance_approval_request_id = excluded.governance_approval_request_id,
                    governance_operation_id = excluded.governance_operation_id,
                    credential_sha256 = excluded.credential_sha256,
                    key_id = excluded.key_id
                """,
                (
                    pid, provenance["actor_id"], now, digest, approval_request_id, operation_id,
                    provenance["credential_sha256"], provenance["key_id"],
                ),
            )
            affected_patterns = [
                str(r["pattern_key"])
                for r in conn.execute(
                    """
                    SELECT DISTINCT pattern_key FROM global_intelligence_contributions
                    WHERE contributor_digest = ? AND lifecycle_status IN ('APPROVED','AGGREGATED','INDEXED')
                    """,
                    (digest,),
                ).fetchall()
            ]
            conn.execute(
                """
                UPDATE global_intelligence_contributions
                SET lifecycle_status = 'WITHDRAWN', updated_at = ?
                WHERE contributor_digest = ?
                """,
                (now, digest),
            )
            retired_count = 0
            for pkey in affected_patterns:
                pat_row = conn.execute(
                    "SELECT status FROM global_architectural_patterns WHERE pattern_key = ?",
                    (pkey,),
                ).fetchone()
                if not pat_row:
                    continue
                surviving = int(
                    conn.execute(
                        """
                        SELECT count(DISTINCT c.contributor_digest)
                        FROM global_intelligence_contributions AS c
                        JOIN global_sharing_policies AS s
                          ON s.contributor_digest = c.contributor_digest
                        WHERE c.pattern_key = ?
                          AND c.lifecycle_status IN ('APPROVED','AGGREGATED','INDEXED')
                          AND c.governance_approval_request_id != '' AND c.credential_sha256 != ''
                          AND s.authorized = 1 AND s.withdrawn_at = ''
                          AND s.governance_approval_request_id != '' AND s.credential_sha256 != ''
                        """,
                        (pkey,),
                    ).fetchone()[0]
                )
                if surviving < self.min_contributors:
                    conn.execute(
                        """
                        UPDATE global_architectural_patterns
                        SET contributor_count = ?, status = 'WITHDRAWN', aggregation_revision = aggregation_revision + 1, updated_at = ?
                        WHERE pattern_key = ?
                        """,
                        (surviving, now, pkey),
                    )
                    if str(pat_row["status"]) in ("APPROVED", "INDEXED"):
                        retired_count += 1
                else:
                    conn.execute(
                        """
                        UPDATE global_architectural_patterns
                        SET contributor_count = ?, aggregation_revision = aggregation_revision + 1, updated_at = ?
                        WHERE pattern_key = ?
                        """,
                        (surviving, now, pkey),
                    )
            conn.commit()
        return {
            "project_id": pid,
            "withdrawn": True,
            "patterns_checked": len(affected_patterns),
            "patterns_retired_below_threshold": retired_count,
        }

    def get_sharing_policy(self, project_id: str) -> GlobalSharingPolicy:
        pid = validate_project_id(project_id)
        if self.read_only and not self.global_db_path.is_file():
            return GlobalSharingPolicy(project_id=pid, authorized=False)
        expected_digest = self._contributor_digest(pid)
        with self._connect() as conn:
            has_tbl = conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='global_sharing_policies'"
            ).fetchone()
            if not has_tbl:
                return GlobalSharingPolicy(project_id=pid, authorized=False)
            row = conn.execute(
                "SELECT * FROM global_sharing_policies WHERE project_id = ?",
                (pid,),
            ).fetchone()
            if not row:
                return GlobalSharingPolicy(project_id=pid, authorized=False)
            required_columns = {
                "governance_approval_request_id", "governance_operation_id",
                "credential_sha256", "key_id", "contributor_digest",
            }
            if not required_columns.issubset(row.keys()):
                return GlobalSharingPolicy(project_id=pid, authorized=False)
            request_id = str(row["governance_approval_request_id"] or "")
            operation_id = str(row["governance_operation_id"] or "")
            credential_sha256 = str(row["credential_sha256"] or "").lower()
            key_id = str(row["key_id"] or "")
            governance_provenance_present = bool(
                request_id
                and operation_id
                and key_id
                and str(row["contributor_digest"] or "") == expected_digest
                and len(credential_sha256) == 64
                and all(ch in "0123456789abcdef" for ch in credential_sha256)
            )
            return GlobalSharingPolicy(
                project_id=str(row["project_id"]),
                authorized=bool(row["authorized"]) and not str(row["withdrawn_at"]) and governance_provenance_present,
                authorized_by=str(row["authorized_by"]),
                authorized_at=str(row["authorized_at"]),
                withdrawn_at=str(row["withdrawn_at"]),
                retention_policy=str(row["retention_policy"]),
                governance_provenance_present=governance_provenance_present,
                governance_approval_request_id=request_id,
            )

    def _forbidden_project_tokens(self, project_id: str) -> set[str]:
        tokens: set[str] = set()

        def _add_variants(raw: str) -> None:
            clean = raw.strip().lower()
            if len(clean) >= 4:
                tokens.add(clean)
                tokens.add(clean.replace("_", "-"))
                tokens.add(clean.replace("-", "_"))
                spaced = re.sub(r"[-_]+", " ", clean).strip()
                if len(spaced) >= 4:
                    tokens.add(spaced)

        _add_variants(project_id)
        if self.registry is not None:
            for p in self.registry.list_projects():
                _add_variants(str(p.get("project_id", "")))
                _add_variants(str(p.get("project_name", "")))
        return {t for t in tokens if len(t) >= 4}

    def sanitize_and_validate(
        self,
        *,
        project_id: str,
        category: str,
        title: str,
        description: str,
    ) -> list[str]:
        """Reject any payload carrying secrets, paths, emails/IPs, internal IDs/hashes, raw code, or identifying project tokens."""
        reasons: list[str] = []
        if category not in PERMITTED_GLOBAL_CATEGORIES:
            reasons.append(f"DISALLOWED_CATEGORY:{category}")
        combined = f"{title}\n{description}".strip()
        if len(title.strip()) < 5 or len(description.strip()) < 12:
            reasons.append("INSUFFICIENT_ABSTRACTION_DETAIL")
        if _SECRET_PATTERNS.search(combined):
            reasons.append("DISCLOSURE_RISK_SECRET_PATTERN")
        if _PATH_PATTERN.search(combined):
            reasons.append("DISCLOSURE_RISK_FILE_PATH")
        if _CODE_PATTERN.search(combined):
            reasons.append("DISCLOSURE_RISK_RAW_SOURCE_CODE")
        if _EMAIL_IP_PATTERN.search(combined):
            reasons.append("DISCLOSURE_RISK_EMAIL_OR_IP")
        if _INTERNAL_ID_OR_HASH_PATTERN.search(combined):
            reasons.append("DISCLOSURE_RISK_INTERNAL_ID_OR_HASH")

        low = combined.lower()
        for tok in sorted(self._forbidden_project_tokens(project_id)):
            if re.search(rf"\b{re.escape(tok)}\b", low):
                reasons.append("DISCLOSURE_RISK_PROJECT_IDENTIFIER")
                break
        return reasons

