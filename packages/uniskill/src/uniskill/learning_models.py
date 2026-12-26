"""Canonical learning proposal models, safety screening, conflict detection, and SQLite schema."""

from __future__ import annotations

import hashlib
import re
import sqlite3
import threading
import time
from datetime import datetime, timezone
from enum import StrEnum
from pathlib import Path
from typing import Dict, List, Literal, Optional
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

    for label, pattern in _SECRET_PATTERNS:
        if pattern.search(stripped):
            return SafetyScreeningResult(
                accepted=False,
                classification=LearningClassification.SECURITY_SENSITIVE,
                risk_level="CRITICAL",
                flags=[f"SECRET_DETECTED:{label}"],
                rejection_reason=f"SECRET_DETECTED: Candidate contains sensitive material ({label}).",
            )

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


_DB_INIT_LOCKS_GUARD = threading.Lock()
_DB_INIT_LOCKS: Dict[str, threading.RLock] = {}


def _get_db_lock(db_path: Path) -> threading.RLock:
    key = str(Path(db_path).resolve())
    with _DB_INIT_LOCKS_GUARD:
        lock = _DB_INIT_LOCKS.get(key)
        if lock is None:
            lock = threading.RLock()
            _DB_INIT_LOCKS[key] = lock
        return lock


def _enable_wal_mode(conn: sqlite3.Connection, busy_timeout_ms: int = 10000) -> None:
    """Configure busy_timeout, foreign_keys, and WAL mode safely under concurrent connects."""
    conn.execute(f"PRAGMA busy_timeout={int(busy_timeout_ms)}")
    conn.execute("PRAGMA foreign_keys=ON")
    for attempt in range(20):
        try:
            row = conn.execute("PRAGMA journal_mode").fetchone()
            current = str(row[0]).lower() if row else ""
            if current != "wal":
                conn.execute("PRAGMA journal_mode=WAL")
            return
        except sqlite3.OperationalError as exc:
            if "locked" not in str(exc).lower() or attempt == 19:
                raise
            time.sleep(0.01 * min(attempt + 1, 5))


def ensure_learning_proposal_schema(conn: sqlite3.Connection) -> None:
    """Additive SQLite migration for WP-1 proposal ledger & append-only verification bindings."""
    _enable_wal_mode(conn, busy_timeout_ms=10000)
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
    conn.execute(
        "INSERT OR IGNORE INTO skill_learning_schema_version (version, applied_at) VALUES (?, ?)",
        (LEARNING_SCHEMA_VERSION, _utc_iso()),
    )
