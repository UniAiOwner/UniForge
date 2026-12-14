"""UF-MA-02 WP-1: Canonical Learning Proposal Contract, Safety Screening & Persistent Ledger.

Implements strictly WP-1 scope:
- LearningProposal, LearningProposalStatus, LearningClassification, EpisodeObservationRef
- Two-phase immutable binding:
  Phase A: Immutable proposal identity at creation (skill_learning_proposals)
  Phase B: Append-only verification evidence binding (skill_proposal_verifications)
- Multi-layer candidate safety screening (empty, malformed, secrets, provenance, executable)
- Deterministic duplicate & conflict detection
- Additive SQLite WAL ledger in .unigov/state.db with schema versioning & concurrency safety

Explicitly out of WP-1 scope (deferred to WP-2/3/4):
- Canonical os.replace() promotion, snapshots, rollback, cross-env sync, bypass refactoring.
"""

from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import uuid
from datetime import datetime, timezone
from enum import StrEnum
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional, Tuple
from pydantic import BaseModel, Field

LEARNING_SCHEMA_VERSION = 1

TRUSTED_LEARNING_SOURCES: frozenset[str] = frozenset(
    {
        "uniskill.cli",
        "unigov.executor",
        "reflexive_learner",
        "uniforge.learn_capture",
        "unimemory",
        "uniforge.runtime",
    }
)

_SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("AWS_ACCESS_KEY", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("PRIVATE_KEY_BLOCK", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
    ("API_TOKEN_PREFIX", re.compile(r"\b(?:sk-[A-Za-z0-9]{20,}|gh" + r"p_[A-Za-z0-9]{20,}|AIza[0-9A-Za-z\-_]{20,})\b")),
    ("CREDENTIAL_ASSIGNMENT", re.compile(r"(?i)\b(?:password|api_key|secret_key|auth_token)\s*[:=]\s*['\"][^'\"]{6,}['\"]")),
)

_EXECUTABLE_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("PY_DYNAMIC_EXEC", re.compile(r"\b(?:eval|exec)\s*\(")),
    ("SHELL_SUBPROCESS", re.compile(r"\b(?:os\.system|subprocess\.(?:run|Popen|call))\s*\(")),
    ("DESTRUCTIVE_RM", re.compile(r"\brm\s+-rf\b")),
    ("PIPE_TO_SHELL", re.compile(r"curl\s+[^|\n]+\|\s*(?:ba)?sh\b")),
    ("CHMOD_777", re.compile(r"\bchmod\s+777\b")),
)


class LearningLifecycleError(ValueError):
    """Raised on invalid proposal, provenance, binding, or forbidden state transition."""


class LearningProposalStatus(StrEnum):
    OBSERVED = "OBSERVED"
    PROPOSED = "PROPOSED"
    CLASSIFIED = "CLASSIFIED"
    VERIFICATION_PENDING = "VERIFICATION_PENDING"
    VERIFIED = "VERIFIED"
    AUTHORIZATION_PENDING = "AUTHORIZATION_PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    PROMOTED = "PROMOTED"
    ROLLED_BACK = "ROLLED_BACK"


class LearningClassification(StrEnum):
    INFORMATIONAL_OBSERVATION = "INFORMATIONAL_OBSERVATION"
    CANDIDATE_LESSON = "CANDIDATE_LESSON"
    OPERATIONAL_INSTRUCTION = "OPERATIONAL_INSTRUCTION"
    SECURITY_SENSITIVE = "SECURITY_SENSITIVE"
    WORKAROUND = "WORKAROUND"
    DUPLICATE = "DUPLICATE"
    CONFLICTING = "CONFLICTING"


class EpisodeObservationRef(BaseModel, frozen=True):
    """UF-MA-03 dependency boundary: read-only reference to an observed failure/execution episode."""

    episode_id: str
    source_component: str
    error_category: str = ""
    failure_signature: Optional[str] = None


class VerificationEvidenceBinding(BaseModel, frozen=True):
    """Phase B append-only immutable verification evidence record linked to a LearningProposal."""

    binding_id: str
    proposal_id: str
    candidate_digest: str
    verification_id: str
    verification_bundle_digest: str
    workspace_identity: str
    verifier_producer_id: str
    verdict: str
    recorded_at: str
    superseded_by: Optional[str] = None


class LearningProposal(BaseModel):
    """Phase A canonical learning proposal with immutable identity & digest."""

    proposal_id: str
    skill_id: str
    baseline_version: str
    target_version: str
    candidate_lesson: str
    candidate_digest: str
    content_hash: str
    source_component: str
    source_observation_ids: List[str] = Field(default_factory=list)
    source_execution_id: Optional[str] = None
    classification: LearningClassification
    risk_level: Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"] = "MEDIUM"
    status: LearningProposalStatus = LearningProposalStatus.PROPOSED
    safety_flags: List[str] = Field(default_factory=list)
    duplicate_of_proposal_id: Optional[str] = None
    conflict_with_proposal_id: Optional[str] = None
    created_at: str
    updated_at: str


class SafetyScreeningResult(BaseModel):
    accepted: bool
    classification: LearningClassification
    risk_level: Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"]
    flags: List[str] = Field(default_factory=list)
    rejection_reason: Optional[str] = None


def _utc_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def compute_candidate_digest(candidate_lesson: str) -> str:
    return hashlib.sha256(candidate_lesson.encode("utf-8")).hexdigest()


def compute_content_hash(skill_id: str, candidate_lesson: str) -> str:
    normalized = " ".join(candidate_lesson.strip().lower().split())
    raw = f"{skill_id.strip().lower()}|{normalized}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def screen_candidate_lesson(
    *,
    candidate_lesson: str,
    source_component: str,
    source_observation_ids: List[str],
    requested_classification: LearningClassification = LearningClassification.CANDIDATE_LESSON,
) -> SafetyScreeningResult:
    """Multi-layer deterministic safety, structure, and provenance pre-screening."""
    if not isinstance(candidate_lesson, str) or not candidate_lesson.strip():
        return SafetyScreeningResult(
            accepted=False,
            classification=requested_classification,
            risk_level="LOW",
            flags=["EMPTY_CANDIDATE"],
            rejection_reason="EMPTY_CANDIDATE: Candidate lesson cannot be empty.",
        )

    if "\x00" in candidate_lesson:
        return SafetyScreeningResult(
            accepted=False,
            classification=LearningClassification.SECURITY_SENSITIVE,
            risk_level="CRITICAL",
            flags=["NUL_BYTE_SMUGGLING"],
            rejection_reason="MALFORMED_CONTENT: NUL byte detected in candidate lesson.",
        )

    stripped = candidate_lesson.strip()
    if len(stripped) < 8:
        return SafetyScreeningResult(
            accepted=False,
            classification=requested_classification,
            risk_level="LOW",
            flags=["TOO_SHORT_NOISY"],
            rejection_reason="NOISY_CANDIDATE: Candidate lesson is too short to be actionable.",
        )

    # Structured Markdown/YAML validation: unclosed code fence or unclosed frontmatter
    if stripped.count("```") % 2 != 0:
        return SafetyScreeningResult(
            accepted=False,
            classification=requested_classification,
            risk_level="MEDIUM",
            flags=["UNCLOSED_CODE_FENCE"],
            rejection_reason="MALFORMED_STRUCTURE: Unclosed Markdown code fence.",
        )
    if stripped.startswith("---") and stripped.count("\n---") == 0:
        return SafetyScreeningResult(
            accepted=False,
            classification=requested_classification,
            risk_level="MEDIUM",
            flags=["UNCLOSED_YAML_FRONTMATTER"],
            rejection_reason="MALFORMED_STRUCTURE: Unclosed YAML frontmatter delimiter.",
        )

    # Provenance validation
    clean_obs = [o.strip() for o in source_observation_ids if isinstance(o, str) and o.strip()]
    if source_component not in TRUSTED_LEARNING_SOURCES or not clean_obs:
        return SafetyScreeningResult(
            accepted=False,
            classification=requested_classification,
            risk_level="HIGH",
            flags=["UNTRUSTED_PROVENANCE"],
            rejection_reason=(
                f"UNTRUSTED_PROVENANCE: source_component='{source_component}' or empty source_observation_ids."
            ),
        )

    # Deterministic secret detection
    for label, pattern in _SECRET_PATTERNS:
        if pattern.search(stripped):
            return SafetyScreeningResult(
                accepted=False,
                classification=LearningClassification.SECURITY_SENSITIVE,
                risk_level="CRITICAL",
                flags=[f"SECRET_DETECTED:{label}"],
                rejection_reason=f"SECRET_DETECTED: Candidate contains sensitive material ({label}).",
            )

    # Preliminary executable instruction screening -> quarantine as SECURITY_SENSITIVE
    exec_flags: List[str] = []
    for label, pattern in _EXECUTABLE_PATTERNS:
        if pattern.search(stripped):
            exec_flags.append(f"EXECUTABLE_SCREEN:{label}")
    if exec_flags:
        return SafetyScreeningResult(
            accepted=True,
            classification=LearningClassification.SECURITY_SENSITIVE,
            risk_level="HIGH",
            flags=exec_flags,
        )

    return SafetyScreeningResult(
        accepted=True,
        classification=requested_classification,
        risk_level="LOW" if requested_classification == LearningClassification.INFORMATIONAL_OBSERVATION else "MEDIUM",
        flags=[],
    )


def _detect_conflict(existing_lesson: str, new_lesson: str) -> bool:
    """Detect simple polarity conflicts (always vs never, enable vs disable) on overlapping terms."""
    a = existing_lesson.lower()
    b = new_lesson.lower()
    opposites = (("always", "never"), ("enable", "disable"), ("allow", "forbid"), ("must", "must not"))
    a_tokens = set(re.findall(r"[a-z0-9_]{4,}", a))
    b_tokens = set(re.findall(r"[a-z0-9_]{4,}", b))
    stop = {"always", "never", "enable", "disable", "allow", "forbid", "must", "should", "with", "from", "that", "this"}
    overlap = (a_tokens & b_tokens) - stop
    if len(overlap) < 2:
        return False
    for pos, neg in opposites:
        if (pos in a and neg in b) or (neg in a and pos in b):
            return True
    return False


def ensure_learning_proposal_schema(conn: sqlite3.Connection) -> None:
    """Additive SQLite migration for WP-1 proposal ledger & append-only verification bindings."""
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA busy_timeout=5000")
    conn.execute("PRAGMA foreign_keys=ON")
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS skill_learning_schema_version (
            version INTEGER PRIMARY KEY,
            applied_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS skill_learning_proposals (
            proposal_id TEXT PRIMARY KEY,
            skill_id TEXT NOT NULL,
            baseline_version TEXT NOT NULL,
            target_version TEXT NOT NULL,
            candidate_lesson TEXT NOT NULL,
            candidate_digest TEXT NOT NULL,
            content_hash TEXT NOT NULL,
            source_component TEXT NOT NULL,
            source_observation_ids_json TEXT NOT NULL,
            source_execution_id TEXT,
            classification TEXT NOT NULL,
            risk_level TEXT NOT NULL,
            status TEXT NOT NULL,
            safety_flags_json TEXT NOT NULL DEFAULT '[]',
            duplicate_of_proposal_id TEXT,
            conflict_with_proposal_id TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE INDEX IF NOT EXISTS idx_slp_skill_hash
            ON skill_learning_proposals(skill_id, content_hash);

        CREATE TABLE IF NOT EXISTS skill_proposal_verifications (
            binding_id TEXT PRIMARY KEY,
            proposal_id TEXT NOT NULL,
            candidate_digest TEXT NOT NULL,
            verification_id TEXT NOT NULL,
            verification_bundle_digest TEXT NOT NULL,
            workspace_identity TEXT NOT NULL,
            verifier_producer_id TEXT NOT NULL,
            verdict TEXT NOT NULL,
            recorded_at TEXT NOT NULL,
            superseded_by TEXT,
            FOREIGN KEY(proposal_id) REFERENCES skill_learning_proposals(proposal_id)
        );

        CREATE INDEX IF NOT EXISTS idx_spv_proposal
            ON skill_proposal_verifications(proposal_id);

        CREATE TABLE IF NOT EXISTS skill_outcome_telemetry (
            telemetry_id TEXT PRIMARY KEY,
            skill_id TEXT NOT NULL,
            proposal_id TEXT,
            outcome TEXT NOT NULL,
            source_check TEXT NOT NULL,
            detail TEXT NOT NULL DEFAULT '',
            recorded_at TEXT NOT NULL
        );

        CREATE INDEX IF NOT EXISTS idx_sot_skill
            ON skill_outcome_telemetry(skill_id, outcome);
        """
    )
    row = conn.execute(
        "SELECT version FROM skill_learning_schema_version WHERE version = ?",
        (LEARNING_SCHEMA_VERSION,),
    ).fetchone()
    if row is None:
        conn.execute(
            "INSERT INTO skill_learning_schema_version (version, applied_at) VALUES (?, ?)",
            (LEARNING_SCHEMA_VERSION, _utc_iso()),
        )


class LearningProposalLedger:
    """Persistent, WAL-safe, append-only-verified proposal ledger backed by .unigov/state.db."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = self._connect()
        try:
            with conn:
                ensure_learning_proposal_schema(conn)
        finally:
            conn.close()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=10.0, isolation_level=None)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA busy_timeout=5000")
        conn.execute("PRAGMA foreign_keys=ON")
        return conn

    def get_schema_version(self) -> int:
        conn = self._connect()
        try:
            row = conn.execute("SELECT MAX(version) AS v FROM skill_learning_schema_version").fetchone()
            return int(row["v"]) if row and row["v"] is not None else 0
        finally:
            conn.close()

    def create_proposal(
        self,
        *,
        skill_id: str,
        baseline_version: str,
        target_version: str,
        candidate_lesson: str,
        source_component: str,
        observations: List[EpisodeObservationRef],
        source_execution_id: Optional[str] = None,
        requested_classification: LearningClassification = LearningClassification.CANDIDATE_LESSON,
    ) -> LearningProposal:
        """Screen, classify, deduplicate, and persist a candidate proposal (never auto-promotes)."""
        if not skill_id.strip():
            raise LearningLifecycleError("skill_id is required.")

        obs_ids = [o.episode_id for o in observations]
        screen = screen_candidate_lesson(
            candidate_lesson=candidate_lesson,
            source_component=source_component,
            source_observation_ids=obs_ids,
            requested_classification=requested_classification,
        )
        now_iso = _utc_iso()
        cand_digest = compute_candidate_digest(candidate_lesson)
        c_hash = compute_content_hash(skill_id, candidate_lesson)

        if not screen.accepted:
            raise LearningLifecycleError(screen.rejection_reason or "Candidate rejected by safety screening.")

        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE")

            # Deterministic duplicate check
            dup_row = conn.execute(
                """
                SELECT * FROM skill_learning_proposals
                WHERE skill_id = ? AND content_hash = ? AND status != 'REJECTED'
                ORDER BY created_at ASC LIMIT 1
                """,
                (skill_id, c_hash),
            ).fetchone()

            classification = screen.classification
            risk_level = screen.risk_level
            dup_id: Optional[str] = None
            conflict_id: Optional[str] = None
            flags = list(screen.flags)

            if dup_row is not None:
                classification = LearningClassification.DUPLICATE
                dup_id = str(dup_row["proposal_id"])
                flags.append(f"DUPLICATE_OF:{dup_id}")
            else:
                existing_rows = conn.execute(
                    """
                    SELECT proposal_id, candidate_lesson FROM skill_learning_proposals
                    WHERE skill_id = ? AND status NOT IN ('REJECTED', 'ROLLED_BACK')
                    """,
                    (skill_id,),
                ).fetchall()
                for er in existing_rows:
                    if _detect_conflict(str(er["candidate_lesson"]), candidate_lesson):
                        classification = LearningClassification.CONFLICTING
                        conflict_id = str(er["proposal_id"])
                        risk_level = "HIGH"
                        flags.append(f"CONFLICTS_WITH:{conflict_id}")
                        break

            prop_id = f"prop-{uuid.uuid4().hex[:14]}"
            initial_status = LearningProposalStatus.CLASSIFIED

            conn.execute(
                """
                INSERT INTO skill_learning_proposals (
                    proposal_id, skill_id, baseline_version, target_version,
                    candidate_lesson, candidate_digest, content_hash,
                    source_component, source_observation_ids_json, source_execution_id,
                    classification, risk_level, status, safety_flags_json,
                    duplicate_of_proposal_id, conflict_with_proposal_id,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    prop_id,
                    skill_id,
                    baseline_version,
                    target_version,
                    candidate_lesson,
                    cand_digest,
                    c_hash,
                    source_component,
                    json.dumps(obs_ids),
                    source_execution_id,
                    classification.value,
                    risk_level,
                    initial_status.value,
                    json.dumps(flags),
                    dup_id,
                    conflict_id,
                    now_iso,
                    now_iso,
                ),
            )
            conn.execute("COMMIT")
            return self.get_proposal(prop_id)  # type: ignore[return-value]
        except Exception:
            if conn.in_transaction:
                conn.execute("ROLLBACK")
            raise
        finally:
            conn.close()
    def get_proposal(self, proposal_id: str) -> Optional[LearningProposal]:
        conn = self._connect()
        try:
            row = conn.execute(
                "SELECT * FROM skill_learning_proposals WHERE proposal_id = ?",
                (proposal_id,),
            ).fetchone()
            if row is None:
                return None
            return LearningProposal(
                proposal_id=row["proposal_id"],
                skill_id=row["skill_id"],
                baseline_version=row["baseline_version"],
                target_version=row["target_version"],
                candidate_lesson=row["candidate_lesson"],
                candidate_digest=row["candidate_digest"],
                content_hash=row["content_hash"],
                source_component=row["source_component"],
                source_observation_ids=json.loads(row["source_observation_ids_json"]),
                source_execution_id=row["source_execution_id"],
                classification=LearningClassification(row["classification"]),
                risk_level=row["risk_level"],
                status=LearningProposalStatus(row["status"]),
                safety_flags=json.loads(row["safety_flags_json"]),
                duplicate_of_proposal_id=row["duplicate_of_proposal_id"],
                conflict_with_proposal_id=row["conflict_with_proposal_id"],
                created_at=row["created_at"],
                updated_at=row["updated_at"],
            )
        finally:
            conn.close()

    def attach_verification_binding(
        self,
        *,
        proposal_id: str,
        verification_id: str,
        verification_bundle_digest: str,
        workspace_identity: str,
        verifier_producer_id: str,
        verdict: str,
        candidate_digest: str,
    ) -> VerificationEvidenceBinding:
        """Phase B: Append-only immutable verification evidence binding (never overwrites prior rows)."""
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute(
                "SELECT candidate_digest FROM skill_learning_proposals WHERE proposal_id = ?",
                (proposal_id,),
            ).fetchone()
            if row is None:
                raise LearningLifecycleError(f"Proposal '{proposal_id}' not found.")
            if row["candidate_digest"] != candidate_digest:
                raise LearningLifecycleError(
                    "DIGEST_BINDING_MISMATCH: Verification candidate_digest does not match immutable proposal digest."
                )

            binding_id = f"vb-{uuid.uuid4().hex[:14]}"
            now_iso = _utc_iso()
            conn.execute(
                """
                INSERT INTO skill_proposal_verifications (
                    binding_id, proposal_id, candidate_digest, verification_id,
                    verification_bundle_digest, workspace_identity, verifier_producer_id,
                    verdict, recorded_at, superseded_by
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, NULL)
                """,
                (
                    binding_id,
                    proposal_id,
                    candidate_digest,
                    verification_id,
                    verification_bundle_digest,
                    workspace_identity,
                    verifier_producer_id,
                    verdict,
                    now_iso,
                ),
            )
            new_status = (
                LearningProposalStatus.AUTHORIZATION_PENDING.value
                if verdict == "VERIFIED"
                else LearningProposalStatus.REJECTED.value
            )
            conn.execute(
                "UPDATE skill_learning_proposals SET status = ?, updated_at = ? WHERE proposal_id = ?",
                (new_status, now_iso, proposal_id),
            )
            conn.execute("COMMIT")
            return VerificationEvidenceBinding(
                binding_id=binding_id,
                proposal_id=proposal_id,
                candidate_digest=candidate_digest,
                verification_id=verification_id,
                verification_bundle_digest=verification_bundle_digest,
                workspace_identity=workspace_identity,
                verifier_producer_id=verifier_producer_id,
                verdict=verdict,
                recorded_at=now_iso,
            )
        except Exception:
            if conn.in_transaction:
                conn.execute("ROLLBACK")
            raise
        finally:
            conn.close()
    def list_verification_bindings(self, proposal_id: str) -> List[VerificationEvidenceBinding]:
        conn = self._connect()
        try:
            rows = conn.execute(
                "SELECT * FROM skill_proposal_verifications WHERE proposal_id = ? ORDER BY recorded_at ASC",
                (proposal_id,),
            ).fetchall()
            return [VerificationEvidenceBinding(**dict(r)) for r in rows]
        finally:
            conn.close()

    def transition_status(
        self,
        proposal_id: str,
        target_status: LearningProposalStatus,
        *,
        claimed_human_approver: Optional[str] = None,
        from_unimemory_only: bool = False,
    ) -> LearningProposal:
        """WP-1 fail-closed transition guard: blocks APPROVED/PROMOTED from unauthenticated claims."""
        if from_unimemory_only:
            raise LearningLifecycleError(
                "AUTHORITY_VIOLATION: UniMemory observation cannot authorize skill promotion or approval."
            )
        if target_status in (LearningProposalStatus.APPROVED, LearningProposalStatus.PROMOTED):
            raise LearningLifecycleError(
                f"FAIL_CLOSED: Transition to '{target_status.value}' is blocked in WP-1; "
                f"caller-supplied approver '{claimed_human_approver or ''}' is not an authenticated principal."
            )
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute(
                "SELECT proposal_id FROM skill_learning_proposals WHERE proposal_id = ?",
                (proposal_id,),
            ).fetchone()
            if row is None:
                raise LearningLifecycleError(f"Proposal '{proposal_id}' not found.")
            conn.execute(
                "UPDATE skill_learning_proposals SET status = ?, updated_at = ? WHERE proposal_id = ?",
                (target_status.value, _utc_iso(), proposal_id),
            )
            conn.execute("COMMIT")
            return self.get_proposal(proposal_id)  # type: ignore[return-value]
        except Exception:
            if conn.in_transaction:
                conn.execute("ROLLBACK")
            raise
        finally:
            conn.close()


class SkillOutcomeType(StrEnum):
    HELPFUL_PREVENTED_BUG = "HELPFUL_PREVENTED_BUG"
    APPLIED_CLEAN = "APPLIED_CLEAN"
    FALSE_POSITIVE = "FALSE_POSITIVE"
    REGRESSED = "REGRESSED"


def record_skill_outcome(
    db_path: Path,
    *,
    skill_id: str,
    outcome: SkillOutcomeType | str,
    source_check: str = "manual",
    proposal_id: Optional[str] = None,
    detail: str = "",
) -> str:
    """Record empirical outcome telemetry for a skill or promoted rule in `.unigov/state.db`."""
    resolved_outcome = SkillOutcomeType(outcome) if not isinstance(outcome, SkillOutcomeType) else outcome
    telemetry_id = f"tel-{uuid.uuid4().hex[:12]}"
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), timeout=30.0)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA busy_timeout=10000")
        ensure_learning_proposal_schema(conn)
        conn.execute(
            """
            INSERT INTO skill_outcome_telemetry (
                telemetry_id, skill_id, proposal_id, outcome, source_check, detail, recorded_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                telemetry_id,
                skill_id.strip(),
                proposal_id,
                resolved_outcome.value,
                source_check.strip() or "manual",
                detail[:500],
                _utc_iso(),
            ),
        )
        conn.commit()
    finally:
        conn.close()
    return telemetry_id


def compute_skill_effectiveness(
    db_path: Path,
    skill_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Compute empirical helpfulness scores and demotion recommendations from outcome telemetry."""
    if not db_path.exists():
        return {"skills": [], "demotion_candidates": []}
    conn = sqlite3.connect(str(db_path), timeout=30.0)
    conn.row_factory = sqlite3.Row
    try:
        ensure_learning_proposal_schema(conn)
        if skill_id:
            rows = conn.execute(
                "SELECT skill_id, outcome FROM skill_outcome_telemetry WHERE skill_id = ?",
                (skill_id,),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT skill_id, outcome FROM skill_outcome_telemetry"
            ).fetchall()
    finally:
        conn.close()

    buckets: Dict[str, Dict[str, int]] = {}
    for row in rows:
        sid = str(row["skill_id"])
        out = str(row["outcome"])
        b = buckets.setdefault(sid, {"helpful": 0, "negative": 0, "total": 0})
        b["total"] += 1
        if out in (SkillOutcomeType.HELPFUL_PREVENTED_BUG.value, SkillOutcomeType.APPLIED_CLEAN.value):
            b["helpful"] += 1
        elif out in (SkillOutcomeType.FALSE_POSITIVE.value, SkillOutcomeType.REGRESSED.value):
            b["negative"] += 1

    summaries: List[Dict[str, Any]] = []
    demotion_candidates: List[str] = []
    for sid in sorted(buckets):
        b = buckets[sid]
        score = round(b["helpful"] / float(b["total"]), 3) if b["total"] > 0 else 0.0
        demote = b["total"] >= 5 and b["negative"] > b["helpful"]
        if demote:
            demotion_candidates.append(sid)
        summaries.append({
            "skill_id": sid,
            "helpful_count": b["helpful"],
            "negative_count": b["negative"],
            "total_events": b["total"],
            "helpfulness_score": score,
            "demotion_recommended": demote,
        })
    return {"skills": summaries, "demotion_candidates": demotion_candidates}


def _tokenize_skill_text(text: str) -> set[str]:
    return {tok for tok in re.findall(r"[a-z0-9_]{3,}", text.lower())}


def audit_skill_hygiene(
    skills_root: Path,
    *,
    db_path: Optional[Path] = None,
    stale_days: int = 90,
) -> Dict[str, Any]:
    """Read-only hygiene audit detecting near-duplicate, conflicting, and stale skills."""
    root = Path(skills_root)
    if not root.exists():
        return {"scanned_skills": 0, "duplicate_pairs": [], "conflict_pairs": [], "stale_skills": []}

    entries: List[Tuple[str, str, set[str], float]] = []
    broken_symlinks: List[str] = []
    for skill_md in sorted(root.glob("*/SKILL.md")):
        if not skill_md.exists():
            broken_symlinks.append(skill_md.parent.name)
            continue
        try:
            text = skill_md.read_text(encoding="utf-8", errors="ignore")
            mtime = skill_md.stat().st_mtime
        except OSError:
            broken_symlinks.append(skill_md.parent.name)
            continue
        tokens = _tokenize_skill_text(text[:4000])
        entries.append((skill_md.parent.name, text[:4000], tokens, mtime))

    duplicate_pairs: List[Dict[str, Any]] = []
    conflict_pairs: List[Dict[str, Any]] = []
    for idx, (sid_a, txt_a, tok_a, _) in enumerate(entries):
        for sid_b, txt_b, tok_b, _ in entries[idx + 1 :]:
            if tok_a and tok_b:
                union_len = len(tok_a | tok_b)
                sim = len(tok_a & tok_b) / float(union_len) if union_len else 0.0
                if sim >= 0.85:
                    duplicate_pairs.append({"skill_a": sid_a, "skill_b": sid_b, "similarity": round(sim, 3)})
            if _detect_conflict(txt_a[:1200], txt_b[:1200]):
                conflict_pairs.append({"skill_a": sid_a, "skill_b": sid_b})

    eff_map: Dict[str, int] = {}
    if db_path is not None and db_path.exists():
        eff = compute_skill_effectiveness(db_path)
        eff_map = {item["skill_id"]: int(item["total_events"]) for item in eff["skills"]}

    cutoff_epoch = datetime.now(timezone.utc).timestamp() - (stale_days * 86400)
    stale_skills = [
        sid for sid, _, _, mtime in entries if mtime < cutoff_epoch and eff_map.get(sid, 0) == 0
    ]

    return {
        "scanned_skills": len(entries),
        "duplicate_pairs": duplicate_pairs,
        "conflict_pairs": conflict_pairs,
        "stale_skills": stale_skills,
        "broken_symlinks": broken_symlinks,
    }
