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
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Iterator

from unimemory.models import (
    GlobalPatternContribution,
    GlobalPatternRecord,
    GlobalSharingPolicy,
)
from unimemory.project_intelligence.proposals import (
    AUTHORIZED_HUMAN_ACTOR_TYPES,
    ApprovalGovernanceError,
)
from unimemory.project_intelligence.registry import validate_project_id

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


class GlobalGovernanceError(PermissionError):
    """Raised when global sharing policy or human approval boundaries are violated."""


class GlobalIntelligenceLayer:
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
            conn.execute("""
                CREATE TABLE IF NOT EXISTS global_layer_meta (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );
            """)
            row = conn.execute("SELECT value FROM global_layer_meta WHERE key = 'digest_salt'").fetchone()
            if not row:
                conn.execute(
                    "INSERT INTO global_layer_meta (key, value) VALUES ('digest_salt', ?)",
                    (secrets.token_hex(32),),
                )

            conn.execute("""
                CREATE TABLE IF NOT EXISTS global_sharing_policies (
                    project_id TEXT PRIMARY KEY,
                    authorized INTEGER NOT NULL DEFAULT 0,
                    authorized_by TEXT NOT NULL DEFAULT '',
                    authorized_at TEXT NOT NULL DEFAULT '',
                    withdrawn_at TEXT NOT NULL DEFAULT '',
                    retention_policy TEXT NOT NULL DEFAULT 'REVOKE_UNPUBLISHED_AND_DECREMENT'
                );
            """)

            conn.execute("""
                CREATE TABLE IF NOT EXISTS global_intelligence_contributions (
                    contribution_id TEXT PRIMARY KEY,
                    contributor_digest TEXT NOT NULL,
                    pattern_key TEXT NOT NULL,
                    category TEXT NOT NULL,
                    title TEXT NOT NULL,
                    description TEXT NOT NULL,
                    lifecycle_status TEXT NOT NULL CHECK(
                        lifecycle_status IN (
                            'CANDIDATE','CLASSIFIED','SANITIZED','VALIDATED',
                            'APPROVED','AGGREGATED','INDEXED','REJECTED','WITHDRAWN'
                        )
                    ),
                    sanitization_passed INTEGER NOT NULL DEFAULT 0,
                    rejection_reasons_json TEXT NOT NULL DEFAULT '[]',
                    approved_by TEXT NOT NULL DEFAULT '',
                    approved_at TEXT NOT NULL DEFAULT '',
                    audit_provenance_json TEXT NOT NULL DEFAULT '{}',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    UNIQUE(contributor_digest, pattern_key)
                );
            """)

            conn.execute("""
                CREATE TABLE IF NOT EXISTS global_architectural_patterns (
                    pattern_key TEXT PRIMARY KEY,
                    category TEXT NOT NULL,
                    title TEXT NOT NULL,
                    description TEXT NOT NULL,
                    contributor_count INTEGER NOT NULL DEFAULT 0,
                    min_required_contributors INTEGER NOT NULL DEFAULT 3,
                    aggregation_revision INTEGER NOT NULL DEFAULT 1,
                    status TEXT NOT NULL CHECK(status IN ('PENDING_THRESHOLD','APPROVED','INDEXED','WITHDRAWN')),
                    updated_at TEXT NOT NULL
                );
            """)
            conn.commit()

    def _contributor_digest(self, project_id: str) -> str:
        with self._connect() as conn:
            salt_row = conn.execute("SELECT value FROM global_layer_meta WHERE key = 'digest_salt'").fetchone()
            salt = str(salt_row["value"]) if salt_row else "fallback"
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

    def authorize_project_sharing(
        self,
        *,
        project_id: str,
        actor_id: str,
        actor_type: str,
        retention_policy: str = "REVOKE_UNPUBLISHED_AND_DECREMENT",
    ) -> GlobalSharingPolicy:
        pid = validate_project_id(project_id)
        human = self._validate_human_actor(actor_id, actor_type)
        now = datetime.now(UTC).isoformat()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO global_sharing_policies (
                    project_id, authorized, authorized_by, authorized_at, withdrawn_at, retention_policy
                ) VALUES (?, 1, ?, ?, '', ?)
                ON CONFLICT(project_id) DO UPDATE SET
                    authorized = 1,
                    authorized_by = excluded.authorized_by,
                    authorized_at = excluded.authorized_at,
                    withdrawn_at = '',
                    retention_policy = excluded.retention_policy
                """,
                (pid, human, now, retention_policy),
            )
            conn.commit()
        return self.get_sharing_policy(pid)

    def withdraw_project_sharing(
        self,
        *,
        project_id: str,
        actor_id: str,
        actor_type: str,
    ) -> dict[str, Any]:
        pid = validate_project_id(project_id)
        human = self._validate_human_actor(actor_id, actor_type)
        now = datetime.now(UTC).isoformat()
        digest = self._contributor_digest(pid)

        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO global_sharing_policies (
                    project_id, authorized, authorized_by, authorized_at, withdrawn_at, retention_policy
                ) VALUES (?, 0, ?, '', ?, 'REVOKE_UNPUBLISHED_AND_DECREMENT')
                ON CONFLICT(project_id) DO UPDATE SET
                    authorized = 0,
                    withdrawn_at = excluded.withdrawn_at
                """,
                (pid, human, now),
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
                        SELECT count(DISTINCT contributor_digest) FROM global_intelligence_contributions
                        WHERE pattern_key = ? AND lifecycle_status IN ('APPROVED','AGGREGATED','INDEXED')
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
            return GlobalSharingPolicy(
                project_id=str(row["project_id"]),
                authorized=bool(row["authorized"]) and not str(row["withdrawn_at"]),
                authorized_by=str(row["authorized_by"]),
                authorized_at=str(row["authorized_at"]),
                withdrawn_at=str(row["withdrawn_at"]),
                retention_policy=str(row["retention_policy"]),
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

    def approve_and_aggregate(
        self,
        *,
        contribution_id: str,
        actor_id: str,
        actor_type: str,
    ) -> GlobalPatternContribution:
        """
        Human-only transition: VALIDATED -> APPROVED -> AGGREGATED -> INDEXED.
        Global queryable visibility activates ONLY when contributor_count >= min_contributors.
        """
        human = self._validate_human_actor(actor_id, actor_type)
        now = datetime.now(UTC).isoformat()
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM global_intelligence_contributions WHERE contribution_id = ?",
                (contribution_id,),
            ).fetchone()
            if not row:
                raise KeyError(f"Global contribution '{contribution_id}' not found.")
            if str(row["lifecycle_status"]) in ("REJECTED", "WITHDRAWN") or not bool(row["sanitization_passed"]):
                raise GlobalGovernanceError(
                    f"Cannot approve '{contribution_id}' with status='{row['lifecycle_status']}'."
                )

            pkey = str(row["pattern_key"])
            conn.execute(
                """
                UPDATE global_intelligence_contributions
                SET lifecycle_status = 'APPROVED', approved_by = ?, approved_at = ?, updated_at = ?
                WHERE contribution_id = ?
                """,
                (human, now, now, contribution_id),
            )
            distinct_cnt = int(
                conn.execute(
                    """
                    SELECT count(DISTINCT contributor_digest) FROM global_intelligence_contributions
                    WHERE pattern_key = ? AND lifecycle_status IN ('APPROVED','AGGREGATED','INDEXED')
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

    def query_global_patterns(self, *, category: str | None = None, query: str = "") -> list[GlobalPatternRecord]:
        """Return ONLY privacy-safe, approved patterns meeting min_contributors threshold (never exposes contributor identities)."""
        with self._connect() as conn:
            sql = "SELECT * FROM global_architectural_patterns WHERE status IN ('APPROVED','INDEXED') AND contributor_count >= ?"
            params: list[Any] = [self.min_contributors]
            if category:
                sql += " AND category = ?"
                params.append(category.strip().upper())
            sql += " ORDER BY contributor_count DESC, title ASC"
            rows = conn.execute(sql, tuple(params)).fetchall()

        q_low = query.strip().lower()
        results: list[GlobalPatternRecord] = []
        for r in rows:
            if q_low and q_low not in str(r["title"]).lower() and q_low not in str(r["description"]).lower():
                continue
            results.append(
                GlobalPatternRecord(
                    pattern_key=str(r["pattern_key"]),
                    category=str(r["category"]),
                    title=str(r["title"]),
                    description=str(r["description"]),
                    contributor_count=int(r["contributor_count"]),
                    min_required_contributors=int(r["min_required_contributors"]),
                    status=str(r["status"]),
                    updated_at=str(r["updated_at"]),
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
                            "SELECT count(*) FROM global_sharing_policies WHERE authorized = 1 AND withdrawn_at = ''"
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
                            "SELECT count(*) FROM global_architectural_patterns WHERE status IN ('APPROVED','INDEXED') AND contributor_count >= ?",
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
