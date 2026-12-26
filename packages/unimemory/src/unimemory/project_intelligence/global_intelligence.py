"""
UPIS Phase 6.3: Controlled Global Intelligence Layer (`.uniforge/registry/global_intelligence.db`).

Strict privacy, governance, and isolation guarantees:
- Deny-by-default cross-project sharing (registration != opt-in).
- Explicit human/governor/founder authorization & auditable withdrawal/retention.
- Conservative anonymization & disclosure protection rejecting project IDs, paths,
  secrets, emails, IPs, and raw source code.
- Lifecycle: CANDIDATE -> CLASSIFIED -> SANITIZED -> VALIDATED -> APPROVED -> AGGREGATED -> INDEXED.
- Enforces configurable minimum independent contributors (default >= 3).
- Zero runtime dependency from per-project DBs onto the global layer.
"""

from __future__ import annotations
import hashlib
import json
import re
import sqlite3
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Iterator
from unimemory.models import (
    GlobalPatternContribution,
    GlobalPatternRecord,
)
from unimemory.project_intelligence.registry import validate_project_id
from unimemory.project_intelligence.global_approvals import GlobalApprovalsMixin, GlobalGovernanceError
from unimemory.project_intelligence.global_schema import init_global_schema
from unimemory.project_intelligence.global_sharing import GlobalSharingMixin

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


class GlobalIntelligenceLayer(GlobalApprovalsMixin, GlobalSharingMixin):
    """Privacy-preserving cross-project architectural pattern aggregator."""

    def __init__(
        self,
        global_db_path: Path | str,
        *,
        registry: Any | None = None,
        min_contributors: int = 3,
        read_only: bool = False,
    ) -> None:
        if min_contributors < 3:
            raise ValueError("min_contributors must be at least 3 for disclosure protection.")
        self.global_db_path = Path(global_db_path).resolve()
        self.registry = registry
        self.min_contributors = min_contributors
        self.read_only = read_only
        if not read_only:
            self._init_schema()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        if self.read_only:
            if not self.global_db_path.is_file():
                raise FileNotFoundError(f"Global intelligence DB not initialized: {self.global_db_path}")
            wal_path = Path(f"{self.global_db_path}-wal")
            q_params = "mode=ro" if (wal_path.exists() and wal_path.stat().st_size > 0) else "mode=ro&immutable=1"
            conn = sqlite3.connect(f"{self.global_db_path.as_uri()}?{q_params}", uri=True, timeout=10.0)
            conn.row_factory = sqlite3.Row
            try:
                yield conn
            finally:
                conn.close()
            return
        self.global_db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(self.global_db_path), timeout=10.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA journal_mode = WAL;")
        try:
            yield conn
            if conn.in_transaction:
                conn.commit()
        except Exception:
            if conn.in_transaction:
                conn.rollback()
            raise
        finally:
            conn.close()

    def _init_schema(self) -> None:
        with self._connect() as conn:
            init_global_schema(conn)

    def submit_candidate(
        self,
        *,
        project_id: str,
        category: str,
        title: str,
        description: str,
        pattern_key: str | None = None,
    ) -> GlobalPatternContribution:
        """
        Execute CANDIDATE -> CLASSIFIED -> SANITIZED -> VALIDATED (or REJECTED).
        Requires explicit active sharing opt-in (deny-by-default).
        """
        pid = validate_project_id(project_id)
        policy = self.get_sharing_policy(pid)
        if not policy.authorized:
            raise GlobalGovernanceError(
                f"Project '{pid}' is NOT authorized for Global Intelligence sharing (deny-by-default)."
            )

        norm_cat = category.strip().upper()
        clean_title = " ".join(title.split())
        clean_desc = " ".join(description.split())
        pkey = pattern_key or hashlib.sha256(f"{norm_cat}|{clean_title.lower()}".encode()).hexdigest()[:16]
        digest = self._contributor_digest(pid)
        cid = f"gcontrib-{hashlib.sha256(f'{digest}:{pkey}'.encode()).hexdigest()[:14]}"
        now = datetime.now(UTC).isoformat()

        reasons = self.sanitize_and_validate(
            project_id=pid,
            category=norm_cat,
            title=clean_title,
            description=clean_desc,
        )
        sanitization_passed = len(reasons) == 0
        status = "VALIDATED" if sanitization_passed else "REJECTED"

        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO global_intelligence_contributions (
                    contribution_id, contributor_digest, pattern_key, category, title, description,
                    lifecycle_status, sanitization_passed, rejection_reasons_json, approved_by,
                    approved_at, audit_provenance_json, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, '', '', ?, ?, ?)
                ON CONFLICT(contributor_digest, pattern_key) DO UPDATE SET
                    category = excluded.category,
                    title = excluded.title,
                    description = excluded.description,
                    lifecycle_status = excluded.lifecycle_status,
                    sanitization_passed = excluded.sanitization_passed,
                    rejection_reasons_json = excluded.rejection_reasons_json,
                    updated_at = excluded.updated_at
                """,
                (
                    cid,
                    digest,
                    pkey,
                    norm_cat,
                    clean_title,
                    clean_desc,
                    status,
                    1 if sanitization_passed else 0,
                    json.dumps(reasons),
                    json.dumps({"sanitized": sanitization_passed, "category": norm_cat}),
                    now,
                    now,
                ),
            )
            conn.commit()
            row = conn.execute(
                "SELECT * FROM global_intelligence_contributions WHERE contributor_digest = ? AND pattern_key = ?",
                (digest, pkey),
            ).fetchone()
        return self._row_to_contrib(row)

    def _contribution_approval_scope_from_row(self, row: sqlite3.Row) -> dict[str, str]:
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
        digest = hashlib.sha256(
            json.dumps(content, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        ).hexdigest()
        return {
            "contribution_id": content["contribution_id"],
            "contributor_digest": content["contributor_digest"],
            "pattern_key": content["pattern_key"],
            "content_digest": digest,
            "lifecycle_status": str(row["lifecycle_status"]),
            "decision": "APPROVE",
        }

    def contribution_approval_scope(self, contribution_id: str) -> dict[str, str]:
        clean_id = contribution_id.strip()
        if not clean_id:
            raise ValueError("contribution_id is required")
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM global_intelligence_contributions WHERE contribution_id = ?",
                (clean_id,),
            ).fetchone()
        if row is None:
            raise KeyError(f"Global contribution '{clean_id}' not found")
        return self._contribution_approval_scope_from_row(row)

    def approve_and_aggregate(
        self,
        *,
        contribution_id: str,
        governance_db_path: Path | str,
        approval_request_id: str,
    ) -> GlobalPatternContribution:
        """
        Human-only transition: VALIDATED -> APPROVED -> AGGREGATED -> INDEXED.
        Requires a UniGov credential-bound human decision for the exact contribution content.
        """
        if self.read_only:
            raise GlobalGovernanceError("Cannot approve contributions from a read-only GlobalIntelligenceLayer")
        if not self._verify_active_source_provenance(governance_db_path):
            raise GlobalGovernanceError("Existing source consent or contribution provenance is not valid")
        scope = self.contribution_approval_scope(contribution_id)
        operation_id = self.aggregate_approval_operation_id(
            scope, operation_type="GLOBAL_CONTRIBUTION_APPROVAL"
        )
        provenance = self._verify_unigov_approval_record(
            governance_db_path,
            approval_request_id=approval_request_id,
            operation_id=operation_id,
            operation_type="GLOBAL_CONTRIBUTION_APPROVAL",
            scope=scope,
        )
        now = datetime.now(UTC).isoformat()
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM global_intelligence_contributions WHERE contribution_id = ?",
                (contribution_id,),
            ).fetchone()
            if not row:
                raise KeyError(f"Global contribution '{contribution_id}' not found.")
            if self._contribution_approval_scope_from_row(row) != scope:
                raise GlobalGovernanceError("Contribution content or lifecycle changed after UniGov approval request")
            active_consent = conn.execute(
                """
                SELECT 1 FROM global_sharing_policies
                WHERE contributor_digest = ? AND authorized = 1 AND withdrawn_at = ''
                  AND governance_approval_request_id != '' AND credential_sha256 != ''
                LIMIT 1
                """,
                (str(row["contributor_digest"]),),
            ).fetchone()
            if active_consent is None:
                raise GlobalGovernanceError("Source project sharing consent is not currently authorized")
            if str(row["lifecycle_status"]) in ("REJECTED", "WITHDRAWN") or not bool(row["sanitization_passed"]):
                raise GlobalGovernanceError(
                    f"Cannot approve '{contribution_id}' with status='{row['lifecycle_status']}'."
                )

            pkey = str(row["pattern_key"])
            conn.execute(
                """
                UPDATE global_intelligence_contributions
                SET lifecycle_status = 'APPROVED', approved_by = ?, approved_at = ?, updated_at = ?,
                    governance_approval_request_id = ?, governance_operation_id = ?,
                    credential_sha256 = ?, key_id = ?
                WHERE contribution_id = ?
                """,
                (
                    provenance["actor_id"], now, now, approval_request_id, operation_id,
                    provenance["credential_sha256"], provenance["key_id"], contribution_id,
                ),
            )
            distinct_cnt = int(
                conn.execute(
                    """
                    SELECT count(DISTINCT c.contributor_digest)
                    FROM global_intelligence_contributions AS c
                    JOIN global_sharing_policies AS s
                      ON s.contributor_digest = c.contributor_digest
                    WHERE c.pattern_key = ?
                      AND c.lifecycle_status IN ('APPROVED','AGGREGATED','INDEXED')
                      AND c.governance_approval_request_id != ''
                      AND c.credential_sha256 != ''
                      AND s.authorized = 1 AND s.withdrawn_at = ''
                      AND s.governance_approval_request_id != ''
                      AND s.credential_sha256 != ''
                    """,
                    (pkey,),
                ).fetchone()[0]
            )
            pattern_status = "INDEXED" if distinct_cnt >= self.min_contributors else "PENDING_THRESHOLD"
            if distinct_cnt >= self.min_contributors:
                conn.execute(
                    """
                    UPDATE global_intelligence_contributions
                    SET lifecycle_status = 'INDEXED', updated_at = ?
                    WHERE pattern_key = ? AND lifecycle_status IN ('APPROVED','AGGREGATED')
                      AND governance_approval_request_id != '' AND credential_sha256 != ''
                      AND contributor_digest IN (
                          SELECT contributor_digest FROM global_sharing_policies
                          WHERE authorized = 1 AND withdrawn_at = ''
                            AND governance_approval_request_id != '' AND credential_sha256 != ''
                      )
                    """,
                    (now, pkey),
                )

            conn.execute(
                """
                INSERT INTO global_architectural_patterns (
                    pattern_key, category, title, description, contributor_count,
                    min_required_contributors, aggregation_revision, status, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, 1, ?, ?)
                ON CONFLICT(pattern_key) DO UPDATE SET
                    contributor_count = excluded.contributor_count,
                    min_required_contributors = excluded.min_required_contributors,
                    aggregation_revision = global_architectural_patterns.aggregation_revision + 1,
                    status = excluded.status,
                    updated_at = excluded.updated_at
                """,
                (
                    pkey,
                    row["category"],
                    row["title"],
                    row["description"],
                    distinct_cnt,
                    self.min_contributors,
                    pattern_status,
                    now,
                ),
            )
            conn.commit()
            updated = conn.execute(
                "SELECT * FROM global_intelligence_contributions WHERE contribution_id = ?",
                (contribution_id,),
            ).fetchone()
        return self._row_to_contrib(updated)

    def query_global_patterns(
        self,
        *,
        category: str | None = None,
        query: str = "",
        governance_db_path: Path | str | None = None,
    ) -> list[GlobalPatternRecord]:
        """Return patterns only when every active source consent and contribution has live UniGov provenance."""
        if governance_db_path is None or not self._verify_active_source_provenance(governance_db_path):
            return []
        with self._connect() as conn:
            sql = """
                SELECT p.*,
                       count(DISTINCT c.contributor_digest) AS verified_contributor_count
                FROM global_architectural_patterns AS p
                JOIN global_intelligence_contributions AS c
                  ON c.pattern_key = p.pattern_key
                JOIN global_sharing_policies AS s
                  ON s.contributor_digest = c.contributor_digest
                WHERE p.status IN ('APPROVED','INDEXED')
                  AND c.lifecycle_status IN ('APPROVED','AGGREGATED','INDEXED')
                  AND c.governance_approval_request_id != ''
                  AND c.credential_sha256 != ''
                  AND s.authorized = 1 AND s.withdrawn_at = ''
                  AND s.governance_approval_request_id != ''
                  AND s.credential_sha256 != ''
            """
            params: list[Any] = []
            if category:
                sql += " AND p.category = ?"
                params.append(category.strip().upper())
            sql += """
                GROUP BY p.pattern_key
                HAVING count(DISTINCT c.contributor_digest) >= ?
                ORDER BY verified_contributor_count DESC, p.title ASC
            """
            params.append(self.min_contributors)
            try:
                rows = conn.execute(sql, tuple(params)).fetchall()
            except sqlite3.Error:
                return []

        q_low = query.strip().lower()
        results: list[GlobalPatternRecord] = []
        for row in rows:
            if q_low and q_low not in str(row["title"]).lower() and q_low not in str(row["description"]).lower():
                continue
            results.append(
                GlobalPatternRecord(
                    pattern_key=str(row["pattern_key"]),
                    category=str(row["category"]),
                    title=str(row["title"]),
                    description=str(row["description"]),
                    contributor_count=int(row["verified_contributor_count"]),
                    min_required_contributors=int(row["min_required_contributors"]),
                    status=str(row["status"]),
                    updated_at=str(row["updated_at"]),
                )
            )
        return results

    def diagnostics(self) -> dict[str, Any]:
        """Non-mutating Global Intelligence Layer health snapshot."""
        if self.read_only and not self.global_db_path.is_file():
            return {
                "available": False,
                "status": "UNINITIALIZED",
                "db_path": str(self.global_db_path),
                "min_contributors": self.min_contributors,
                "authorized_projects_count": 0,
                "contributions_count": 0,
                "published_patterns_count": 0,
            }
        try:
            with self._connect() as conn:
                check = conn.execute("PRAGMA quick_check;").fetchone()[0]
                tables = {
                    str(r[0])
                    for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
                }
                opt_in_cnt = (
                    int(
                        conn.execute(
                            """SELECT count(*) FROM global_sharing_policies
                               WHERE authorized = 1 AND withdrawn_at = ''
                                 AND governance_approval_request_id != '' AND credential_sha256 != ''"""
                        ).fetchone()[0]
                    )
                    if "global_sharing_policies" in tables
                    else 0
                )
                contrib_cnt = (
                    int(conn.execute("SELECT count(*) FROM global_intelligence_contributions").fetchone()[0])
                    if "global_intelligence_contributions" in tables
                    else 0
                )
                published_cnt = (
                    int(
                        conn.execute(
                            """
                            SELECT count(*) FROM (
                                SELECT p.pattern_key
                                FROM global_architectural_patterns AS p
                                JOIN global_intelligence_contributions AS c
                                  ON c.pattern_key = p.pattern_key
                                JOIN global_sharing_policies AS s
                                  ON s.contributor_digest = c.contributor_digest
                                WHERE p.status IN ('APPROVED','INDEXED')
                                  AND c.lifecycle_status IN ('APPROVED','AGGREGATED','INDEXED')
                                  AND c.governance_approval_request_id != '' AND c.credential_sha256 != ''
                                  AND s.authorized = 1 AND s.withdrawn_at = ''
                                  AND s.governance_approval_request_id != '' AND s.credential_sha256 != ''
                                GROUP BY p.pattern_key
                                HAVING count(DISTINCT c.contributor_digest) >= ?
                            )
                            """,
                            (self.min_contributors,),
                        ).fetchone()[0]
                    )
                    if "global_architectural_patterns" in tables
                    else 0
                )
            return {
                "available": check == "ok",
                "status": "HEALTHY" if check == "ok" else "DEGRADED",
                "db_path": str(self.global_db_path),
                "min_contributors": self.min_contributors,
                "authorized_projects_count": opt_in_cnt,
                "contributions_count": contrib_cnt,
                "published_patterns_count": published_cnt,
            }
        except Exception as exc:
            return {
                "available": False,
                "status": "UNAVAILABLE",
                "db_path": str(self.global_db_path),
                "error": str(exc)[:200],
            }

    @staticmethod
    def _row_to_contrib(row: sqlite3.Row) -> GlobalPatternContribution:
        return GlobalPatternContribution(
            contribution_id=str(row["contribution_id"]),
            pattern_key=str(row["pattern_key"]),
            category=str(row["category"]),
            title=str(row["title"]),
            description=str(row["description"]),
            lifecycle_status=str(row["lifecycle_status"]),
            contributor_digest=str(row["contributor_digest"]),
            approved_by=str(row["approved_by"]),
            sanitization_passed=bool(row["sanitization_passed"]),
            rejection_reasons=json.loads(row["rejection_reasons_json"] or "[]"),
            created_at=str(row["created_at"]),
        )
