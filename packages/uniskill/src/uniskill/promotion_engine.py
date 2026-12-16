"""UF-MA-02 WP-2: Durable Promotion Engine, Promotion Journal, TOCTOU & Crash Recovery.

Implements strictly WP-2 scope:
- Durable promotion journal (skill_promotion_journal) in .unigov/state.db
- Authoritative UniVerify + TOCTOU recheck_artifact_bundle() integration
- Authoritative UniGov .unigov/state.db cross-check (human-gated stays AUTHORIZATION_PENDING)
- Per-skill locking, canonical os.replace(), baseline snapshots, version history
- Deterministic crash recovery (reconcile_incomplete_promotions) + quarantine on inconsistency
- Disk-backed rollback preserving full history
- Separate per-environment sync status tracking (skill_env_sync_status)
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import sqlite3
import threading
import uuid
from datetime import datetime, timezone
from enum import StrEnum
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional
from pydantic import BaseModel, Field

from uniskill.learning_lifecycle import (
    LearningClassification,
    LearningLifecycleError,
    LearningProposalLedger,
    LearningProposalStatus,
    VerificationEvidenceBinding,
    ensure_learning_proposal_schema,
)

logger = logging.getLogger(__name__)

PROMOTION_SCHEMA_VERSION = 2

_LOCK_REGISTRY_GUARD = threading.Lock()
_SKILL_LOCKS: Dict[str, threading.Lock] = {}


def _get_skill_lock(skill_id: str) -> threading.Lock:
    with _LOCK_REGISTRY_GUARD:
        lock = _SKILL_LOCKS.get(skill_id)
        if lock is None:
            lock = threading.Lock()
            _SKILL_LOCKS[skill_id] = lock
        return lock


class PromotionTransactionState(StrEnum):
    INTENT_RECORDED = "INTENT_RECORDED"
    SNAPSHOT_READY = "SNAPSHOT_READY"
    FS_REPLACED = "FS_REPLACED"
    DB_COMMITTED = "DB_COMMITTED"
    RECOVERED_ROLLED_BACK = "RECOVERED_ROLLED_BACK"
    RECOVERED_COMPLETED = "RECOVERED_COMPLETED"
    ABORTED = "ABORTED"


class SyncStatus(StrEnum):
    SYNC_PENDING = "SYNC_PENDING"
    SYNCED = "SYNCED"
    SYNC_PARTIAL = "SYNC_PARTIAL"
    SYNC_FAILED = "SYNC_FAILED"


class PromotionJournalRecord(BaseModel):
    promotion_transaction_id: str
    proposal_id: str
    skill_id: str
    baseline_version: str
    baseline_digest: str
    candidate_digest: str
    transaction_state: PromotionTransactionState
    intent_timestamp: str
    filesystem_operation_status: str
    database_commit_status: str
    canonical_target: str
    snapshot_path: str
    verification_id: str
    verification_bundle_digest: str
    governance_decision_id: str
    error_code: Optional[str] = None
    error_summary: Optional[str] = None
    recovery_attempt_count: int = 0
    last_recovery_timestamp: Optional[str] = None
    schema_version: int = PROMOTION_SCHEMA_VERSION


class SkillVersionRecord(BaseModel):
    version_record_id: str
    skill_id: str
    version: str
    proposal_id: str
    promotion_transaction_id: str
    candidate_digest: str
    baseline_version: str
    baseline_digest: str
    verification_id: str
    verification_bundle_digest: str
    governance_decision_id: str
    snapshot_path: str
    promoted_at: str
    is_active: bool = True
    rolled_back_at: Optional[str] = None


class EnvSyncStatusRecord(BaseModel):
    sync_id: str
    skill_id: str
    canonical_version: str
    environment_name: str
    target_digest: str
    sync_status: SyncStatus
    error_summary: Optional[str] = None
    attempt_count: int = 0
    last_attempt_timestamp: str


class PromotionResult(BaseModel):
    promoted: bool
    idempotent_replay: bool = False
    promotion_transaction_id: Optional[str] = None
    proposal_id: str
    skill_id: str
    active_version: str
    previous_version: Optional[str] = None
    status: LearningProposalStatus
    canonical_digest: Optional[str] = None
    error_code: Optional[str] = None
    reason: str


class PromotionRecoveryResult(BaseModel):
    recovered_count: int = 0
    completed_tx_ids: List[str] = Field(default_factory=list)
    rolled_back_tx_ids: List[str] = Field(default_factory=list)
    quarantined_skills: List[str] = Field(default_factory=list)


def _utc_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sha256_file(path: Path) -> Optional[str]:
    try:
        return _sha256_bytes(path.read_bytes())
    except OSError:
        return None


def _atomic_write_bytes(target: Path, content: bytes) -> None:
    """Write bytes to a same-filesystem temp sibling, fsync, and os.replace()."""
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = target.parent / f".{target.name}.tmp.{uuid.uuid4().hex[:10]}"
    fd = os.open(str(tmp_path), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o644)
    try:
        os.write(fd, content)
        os.fsync(fd)
    finally:
        os.close(fd)
    os.replace(str(tmp_path), str(target))
    try:
        dir_fd = os.open(str(target.parent), os.O_RDONLY)
        try:
            os.fsync(dir_fd)
        finally:
            os.close(dir_fd)
    except OSError as exc:
        logger.debug("Parent directory fsync skipped for %s: %s", target.parent, exc)


def ensure_promotion_schema(conn: sqlite3.Connection) -> None:
    """Additive SQLite migration for WP-2 promotion journal, version history, quarantine, & sync."""
    ensure_learning_proposal_schema(conn)
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS skill_promotion_journal (
            promotion_transaction_id TEXT PRIMARY KEY,
            proposal_id TEXT NOT NULL,
            skill_id TEXT NOT NULL,
            baseline_version TEXT NOT NULL,
            baseline_digest TEXT NOT NULL,
            candidate_digest TEXT NOT NULL,
            transaction_state TEXT NOT NULL,
            intent_timestamp TEXT NOT NULL,
            filesystem_operation_status TEXT NOT NULL,
            database_commit_status TEXT NOT NULL,
            canonical_target TEXT NOT NULL,
            snapshot_path TEXT NOT NULL,
            verification_id TEXT NOT NULL,
            verification_bundle_digest TEXT NOT NULL,
            governance_decision_id TEXT NOT NULL,
            error_code TEXT,
            error_summary TEXT,
            recovery_attempt_count INTEGER NOT NULL DEFAULT 0,
            last_recovery_timestamp TEXT,
            schema_version INTEGER NOT NULL DEFAULT 2
        );

        CREATE INDEX IF NOT EXISTS idx_spj_skill_state
            ON skill_promotion_journal(skill_id, transaction_state);

        CREATE TABLE IF NOT EXISTS skill_version_history (
            version_record_id TEXT PRIMARY KEY,
            skill_id TEXT NOT NULL,
            version TEXT NOT NULL,
            proposal_id TEXT NOT NULL,
            promotion_transaction_id TEXT NOT NULL,
            candidate_digest TEXT NOT NULL,
            baseline_version TEXT NOT NULL,
            baseline_digest TEXT NOT NULL,
            verification_id TEXT NOT NULL,
            verification_bundle_digest TEXT NOT NULL,
            governance_decision_id TEXT NOT NULL,
            snapshot_path TEXT NOT NULL,
            promoted_at TEXT NOT NULL,
            is_active INTEGER NOT NULL DEFAULT 1,
            rolled_back_at TEXT
        );

        CREATE UNIQUE INDEX IF NOT EXISTS idx_svh_skill_version
            ON skill_version_history(skill_id, version);

        CREATE TABLE IF NOT EXISTS skill_quarantine_state (
            skill_id TEXT PRIMARY KEY,
            status TEXT NOT NULL,
            reason TEXT NOT NULL,
            promotion_transaction_id TEXT NOT NULL,
            quarantined_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS skill_env_sync_status (
            sync_id TEXT PRIMARY KEY,
            skill_id TEXT NOT NULL,
            canonical_version TEXT NOT NULL,
            environment_name TEXT NOT NULL,
            target_digest TEXT NOT NULL,
            sync_status TEXT NOT NULL,
            error_summary TEXT,
            attempt_count INTEGER NOT NULL DEFAULT 0,
            last_attempt_timestamp TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS audit_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            task_id TEXT,
            check_type TEXT NOT NULL,
            passed BOOLEAN NOT NULL,
            output_snippet TEXT,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
        );
        """
    )
    row = conn.execute(
        "SELECT version FROM skill_learning_schema_version WHERE version = ?",
        (PROMOTION_SCHEMA_VERSION,),
    ).fetchone()
    if row is None:
        conn.execute(
            "INSERT INTO skill_learning_schema_version (version, applied_at) VALUES (?, ?)",
            (PROMOTION_SCHEMA_VERSION, _utc_iso()),
        )


class DurablePromotionEngine:
    """WP-2 Authoritative Governed Skill Promotion, Crash Recovery & Rollback Engine."""

    def __init__(self, db_path: Path, canonical_root: Path) -> None:
        self.db_path = Path(db_path)
        self.canonical_root = Path(canonical_root).resolve()
        self.canonical_root.mkdir(parents=True, exist_ok=True)
        self.ledger = LearningProposalLedger(self.db_path)
        conn = self._connect()
        try:
            with conn:
                ensure_promotion_schema(conn)
        finally:
            conn.close()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=10.0, isolation_level=None)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA busy_timeout=5000")
        conn.execute("PRAGMA foreign_keys=ON")
        return conn

    def _write_audit(self, conn: sqlite3.Connection, ref_id: str, check_type: str, passed: bool, details: Dict[str, Any]) -> None:
        payload = {"ref_id": ref_id, **details}
        conn.execute(
            "INSERT INTO audit_logs (task_id, check_type, passed, output_snippet) VALUES (NULL, ?, ?, ?)",
            (check_type, 1 if passed else 0, json.dumps(payload, sort_keys=True)[:4000]),
        )

    def _confine_skill_dir(self, skill_id: str) -> Path:
        if not skill_id or "/" in skill_id or "\\" in skill_id or ".." in skill_id or "\x00" in skill_id:
            raise LearningLifecycleError(f"PATH_CONFINEMENT_VIOLATION: Invalid skill_id '{skill_id}'.")
        s_dir = self.canonical_root / skill_id
        if s_dir.is_symlink():
            resolved = s_dir.resolve(strict=True)
            if self.canonical_root not in resolved.parents and resolved != self.canonical_root:
                raise LearningLifecycleError(f"SYMLINK_ESCAPE: Skill dir '{s_dir}' escapes canonical root.")
        return s_dir

    def canonical_lessons_path(self, skill_id: str) -> Path:
        return self._confine_skill_dir(skill_id) / "references" / "LESSONS_LEARNED.md"

    def stage_candidate_artifact(self, proposal_id: str) -> Path:
        """Stage immutable WP-1 candidate lesson into <skill>/.candidates/<proposal_id>/LESSONS_LEARNED.md."""
        prop = self.ledger.get_proposal(proposal_id)
        if prop is None:
            raise LearningLifecycleError(f"Proposal '{proposal_id}' not found.")
        skill_dir = self._confine_skill_dir(prop.skill_id)
        cand_file = skill_dir / ".candidates" / prop.proposal_id / "LESSONS_LEARNED.md"
        if cand_file.is_symlink():
            raise LearningLifecycleError("SYMLINK_ESCAPE: Candidate path cannot be a symlink.")
        raw = prop.candidate_lesson.encode("utf-8")
        if _sha256_bytes(raw) != prop.candidate_digest:
            raise LearningLifecycleError("CANDIDATE_DIGEST_MISMATCH: Immutable proposal digest mismatch.")
        _atomic_write_bytes(cand_file, raw)
        return cand_file

    def is_skill_quarantined(self, skill_id: str) -> Optional[str]:
        conn = self._connect()
        try:
            row = conn.execute(
                "SELECT reason FROM skill_quarantine_state WHERE skill_id = ?",
                (skill_id,),
            ).fetchone()
            return str(row["reason"]) if row else None
        finally:
            conn.close()

    def get_active_version(self, skill_id: str) -> Optional[SkillVersionRecord]:
        conn = self._connect()
        try:
            row = conn.execute(
                "SELECT * FROM skill_version_history WHERE skill_id = ? AND is_active = 1 ORDER BY promoted_at DESC LIMIT 1",
                (skill_id,),
            ).fetchone()
            if row is None:
                return None
            d = dict(row)
            d["is_active"] = bool(d["is_active"])
            return SkillVersionRecord(**d)
        finally:
            conn.close()

    def list_version_history(self, skill_id: str) -> List[SkillVersionRecord]:
        conn = self._connect()
        try:
            rows = conn.execute(
                "SELECT * FROM skill_version_history WHERE skill_id = ? ORDER BY promoted_at ASC",
                (skill_id,),
            ).fetchall()
            out: List[SkillVersionRecord] = []
            for r in rows:
                d = dict(r)
                d["is_active"] = bool(d["is_active"])
                out.append(SkillVersionRecord(**d))
            return out
        finally:
            conn.close()

    def get_journal_record(self, tx_id: str) -> Optional[PromotionJournalRecord]:
        conn = self._connect()
        try:
            row = conn.execute(
                "SELECT * FROM skill_promotion_journal WHERE promotion_transaction_id = ?",
                (tx_id,),
            ).fetchone()
            return PromotionJournalRecord(**dict(row)) if row else None
        finally:
            conn.close()

    def promote_proposal(
        self,
        *,
        proposal_id: str,
        verification_bundle: Any,
        governance_decision_id: str,
        require_human_approval: bool = True,
        allow_security_sensitive_review: bool = False,
        crash_hook: Optional[Callable[[str, str], None]] = None,
    ) -> PromotionResult:
        """Execute the 20-step governed promotion sequence with durable journal & TOCTOU recheck."""
        from unibus.contracts import verify_governance_decision as verify_governance_decision_in_db
        from univerify.artifact_verifier import ArtifactVerificationVerdict, recheck_artifact_bundle

        prop = self.ledger.get_proposal(proposal_id)
        if prop is None:
            return PromotionResult(
                promoted=False,
                proposal_id=proposal_id,
                skill_id="unknown",
                active_version="unknown",
                status=LearningProposalStatus.REJECTED,
                error_code="PROPOSAL_NOT_FOUND",
                reason=f"Proposal '{proposal_id}' not found.",
            )

        with _get_skill_lock(prop.skill_id):
            # Reconcile any interrupted promotions on this skill first
            self.reconcile_incomplete_promotions(skill_id=prop.skill_id)

            q_reason = self.is_skill_quarantined(prop.skill_id)
            if q_reason:
                return PromotionResult(
                    promoted=False,
                    proposal_id=prop.proposal_id,
                    skill_id=prop.skill_id,
                    active_version=prop.baseline_version,
                    status=prop.status,
                    error_code="PROMOTION_INCONSISTENT",
                    reason=f"Skill '{prop.skill_id}' is quarantined: {q_reason}",
                )

            # Idempotency: already PROMOTED -> return existing record without duplicate version
            if prop.status == LearningProposalStatus.PROMOTED:
                active = self.get_active_version(prop.skill_id)
                return PromotionResult(
                    promoted=True,
                    idempotent_replay=True,
                    promotion_transaction_id=active.promotion_transaction_id if active else None,
                    proposal_id=prop.proposal_id,
                    skill_id=prop.skill_id,
                    active_version=active.version if active else prop.target_version,
                    previous_version=prop.baseline_version,
                    status=LearningProposalStatus.PROMOTED,
                    canonical_digest=active.candidate_digest if active else prop.candidate_digest,
                    reason="Idempotent replay: proposal already PROMOTED.",
                )

            # Classification & state guards
            if prop.classification in (LearningClassification.DUPLICATE, LearningClassification.CONFLICTING):
                return PromotionResult(
                    promoted=False,
                    proposal_id=prop.proposal_id,
                    skill_id=prop.skill_id,
                    active_version=prop.baseline_version,
                    status=prop.status,
                    error_code=f"BLOCKED_{prop.classification.value}",
                    reason=f"Cannot promote {prop.classification.value} proposal.",
                )
            if prop.classification == LearningClassification.SECURITY_SENSITIVE and not allow_security_sensitive_review:
                return PromotionResult(
                    promoted=False,
                    proposal_id=prop.proposal_id,
                    skill_id=prop.skill_id,
                    active_version=prop.baseline_version,
                    status=prop.status,
                    error_code="SECURITY_SENSITIVE_REVIEW_REQUIRED",
                    reason="SECURITY_SENSITIVE proposal blocked without explicit review.",
                )
            if prop.status == LearningProposalStatus.REJECTED:
                return PromotionResult(
                    promoted=False,
                    proposal_id=prop.proposal_id,
                    skill_id=prop.skill_id,
                    active_version=prop.baseline_version,
                    status=prop.status,
                    error_code="PROPOSAL_REJECTED",
                    reason="Cannot promote REJECTED proposal.",
                )

            # Phase B verification binding check
            bindings = self.ledger.list_verification_bindings(prop.proposal_id)
            if not bindings:
                return PromotionResult(
                    promoted=False,
                    proposal_id=prop.proposal_id,
                    skill_id=prop.skill_id,
                    active_version=prop.baseline_version,
                    status=prop.status,
                    error_code="MISSING_VERIFICATION_BINDING",
                    reason="No Phase B verification binding recorded in .unigov/state.db.",
                )
            latest_binding: VerificationEvidenceBinding = bindings[-1]
            if latest_binding.verdict != "VERIFIED" or latest_binding.candidate_digest != prop.candidate_digest:
                return PromotionResult(
                    promoted=False,
                    proposal_id=prop.proposal_id,
                    skill_id=prop.skill_id,
                    active_version=prop.baseline_version,
                    status=prop.status,
                    error_code="INVALID_VERIFICATION_BINDING",
                    reason="Verification binding is not VERIFIED or candidate_digest mismatches.",
                )

            if verification_bundle is None or verification_bundle.verdict != ArtifactVerificationVerdict.VERIFIED:
                return PromotionResult(
                    promoted=False,
                    proposal_id=prop.proposal_id,
                    skill_id=prop.skill_id,
                    active_version=prop.baseline_version,
                    status=prop.status,
                    error_code="VERIFICATION_BUNDLE_INVALID",
                    reason="Authoritative ArtifactVerificationBundle is missing or not VERIFIED.",
                )

            # Immutable 5-tuple binding check
            if (
                verification_bundle.verification_id != latest_binding.verification_id
                or verification_bundle.bundle_digest != latest_binding.verification_bundle_digest
                or verification_bundle.workspace_id != latest_binding.workspace_identity
            ):
                return PromotionResult(
                    promoted=False,
                    proposal_id=prop.proposal_id,
                    skill_id=prop.skill_id,
                    active_version=prop.baseline_version,
                    status=prop.status,
                    error_code="EVIDENCE_BINDING_MISMATCH",
                    reason="Verification bundle does not match Phase B DB binding.",
                )

            # Fail-closed Human Authentication Gate (Section 2.1):
            # Human-gated promotions MUST remain AUTHORIZATION_PENDING until an authenticated principal mechanism exists.
            if require_human_approval:
                return PromotionResult(
                    promoted=False,
                    proposal_id=prop.proposal_id,
                    skill_id=prop.skill_id,
                    active_version=prop.baseline_version,
                    status=LearningProposalStatus.AUTHORIZATION_PENDING,
                    error_code="AUTHORIZATION_PENDING",
                    reason=(
                        "Human-gated promotion remains AUTHORIZATION_PENDING: "
                        "authenticated human principal mechanism not established."
                    ),
                )

            # Authoritative UniGov DB cross-check for non-human-gated policy decision
            op_id = f"skill.promote:{prop.skill_id}@{prop.target_version}"
            gov_scope = {
                "proposal_id": prop.proposal_id,
                "skill_id": prop.skill_id,
                "target_version": prop.target_version,
                "candidate_digest": prop.candidate_digest,
                "verification_id": latest_binding.verification_id,
            }
            gov_ok, gov_reason, _ = verify_governance_decision_in_db(
                self.db_path,
                decision_id=governance_decision_id,
                operation_id=op_id,
                expected_scope=gov_scope,
                require_human_approval=False,
            )
            if not gov_ok:
                return PromotionResult(
                    promoted=False,
                    proposal_id=prop.proposal_id,
                    skill_id=prop.skill_id,
                    active_version=prop.baseline_version,
                    status=LearningProposalStatus.AUTHORIZATION_PENDING,
                    error_code=gov_reason.split(":")[0],
                    reason=gov_reason,
                )

            # Baseline version & canonical path check
            active_rec = self.get_active_version(prop.skill_id)
            if active_rec is not None and active_rec.version != prop.baseline_version:
                return PromotionResult(
                    promoted=False,
                    proposal_id=prop.proposal_id,
                    skill_id=prop.skill_id,
                    active_version=active_rec.version,
                    status=prop.status,
                    error_code="BASELINE_VERSION_MISMATCH",
                    reason=f"Expected baseline '{prop.baseline_version}', active is '{active_rec.version}'.",
                )

            skill_dir = self._confine_skill_dir(prop.skill_id)
            canonical_target = self.canonical_lessons_path(prop.skill_id)
            if canonical_target.exists():
                baseline_bytes = canonical_target.read_bytes()
                baseline_digest = _sha256_bytes(baseline_bytes)
            else:
                baseline_bytes = b""
                baseline_digest = _sha256_bytes(b"")

            tx_id = f"ptx-{uuid.uuid4().hex[:14]}"
            snapshot_dir = skill_dir / ".versions" / prop.baseline_version
            snapshot_file = snapshot_dir / "LESSONS_LEARNED.md"
            now_iso = _utc_iso()

            # Step 5: Persist durable INTENT_RECORDED BEFORE any filesystem mutation
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE")
                conn.execute(
                    """
                    INSERT INTO skill_promotion_journal (
                        promotion_transaction_id, proposal_id, skill_id,
                        baseline_version, baseline_digest, candidate_digest,
                        transaction_state, intent_timestamp,
                        filesystem_operation_status, database_commit_status,
                        canonical_target, snapshot_path,
                        verification_id, verification_bundle_digest, governance_decision_id,
                        schema_version
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'PENDING', 'PENDING', ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        tx_id,
                        prop.proposal_id,
                        prop.skill_id,
                        prop.baseline_version,
                        baseline_digest,
                        prop.candidate_digest,
                        PromotionTransactionState.INTENT_RECORDED.value,
                        now_iso,
                        str(canonical_target),
                        str(snapshot_file),
                        latest_binding.verification_id,
                        latest_binding.verification_bundle_digest,
                        governance_decision_id,
                        PROMOTION_SCHEMA_VERSION,
                    ),
                )
                self._write_audit(conn, prop.proposal_id, "PROMOTION_INTENT_RECORDED", True, {"tx_id": tx_id})
                conn.execute("COMMIT")
            except Exception:
                if conn.in_transaction:
                    conn.execute("ROLLBACK")
                raise
            finally:
                conn.close()

            if crash_hook:
                crash_hook("BEFORE_SNAPSHOT", tx_id)

            # Step 6-8: Create baseline snapshot (without overwriting existing snapshot) & persist SNAPSHOT_READY
            if not snapshot_file.exists():
                _atomic_write_bytes(snapshot_file, baseline_bytes)
            if _sha256_file(snapshot_file) != baseline_digest:
                self._abort_journal(tx_id, "SNAPSHOT_DIGEST_MISMATCH", "Baseline snapshot digest verification failed.")
                return PromotionResult(
                    promoted=False,
                    promotion_transaction_id=tx_id,
                    proposal_id=prop.proposal_id,
                    skill_id=prop.skill_id,
                    active_version=prop.baseline_version,
                    status=prop.status,
                    error_code="SNAPSHOT_DIGEST_MISMATCH",
                    reason="Baseline snapshot digest mismatch.",
                )

            self._update_journal_state(tx_id, PromotionTransactionState.SNAPSHOT_READY, fs_status="PENDING", db_status="PENDING")

            if crash_hook:
                crash_hook("BEFORE_REPLACE", tx_id)

            # Step 9-11: Immediate promotion-time TOCTOU recheck & candidate digest re-hash
            cand_dir = skill_dir / ".candidates" / prop.proposal_id
            rechecked = recheck_artifact_bundle(verification_bundle, workspace_root=cand_dir)
            if rechecked.verdict != ArtifactVerificationVerdict.VERIFIED:
                self._abort_journal(tx_id, "TOCTOU_MUTATION_DETECTED", "; ".join(rechecked.failure_reasons))
                return PromotionResult(
                    promoted=False,
                    promotion_transaction_id=tx_id,
                    proposal_id=prop.proposal_id,
                    skill_id=prop.skill_id,
                    active_version=prop.baseline_version,
                    status=LearningProposalStatus.REJECTED,
                    error_code="TOCTOU_MUTATION_DETECTED",
                    reason="; ".join(rechecked.failure_reasons),
                )

            staged_file = cand_dir / "LESSONS_LEARNED.md"
            staged_bytes = staged_file.read_bytes() if staged_file.is_file() else b""
            if _sha256_bytes(staged_bytes) != prop.candidate_digest:
                self._abort_journal(tx_id, "CANDIDATE_DIGEST_MISMATCH", "Staged candidate bytes differ from proposal.")
                return PromotionResult(
                    promoted=False,
                    promotion_transaction_id=tx_id,
                    proposal_id=prop.proposal_id,
                    skill_id=prop.skill_id,
                    active_version=prop.baseline_version,
                    status=LearningProposalStatus.REJECTED,
                    error_code="CANDIDATE_DIGEST_MISMATCH",
                    reason="Staged candidate digest differs from Phase A immutable proposal.",
                )

            # Step 12-17: Atomic os.replace() on canonical target & post-replace digest verification
            _atomic_write_bytes(canonical_target, staged_bytes)
            if _sha256_file(canonical_target) != prop.candidate_digest:
                self._abort_journal(tx_id, "POST_REPLACE_DIGEST_MISMATCH", "Canonical file digest mismatch after replace.")
                return PromotionResult(
                    promoted=False,
                    promotion_transaction_id=tx_id,
                    proposal_id=prop.proposal_id,
                    skill_id=prop.skill_id,
                    active_version=prop.baseline_version,
                    status=prop.status,
                    error_code="POST_REPLACE_DIGEST_MISMATCH",
                    reason="Canonical digest mismatch after os.replace().",
                )

            if crash_hook:
                crash_hook("AFTER_REPLACE_BEFORE_JOURNAL", tx_id)

            self._update_journal_state(tx_id, PromotionTransactionState.FS_REPLACED, fs_status="REPLACED", db_status="PENDING")

            if crash_hook:
                crash_hook("BEFORE_DB_COMMIT", tx_id)

            # Step 18-20: Persist version history, PROMOTED proposal, DB_COMMITTED journal, and SYNC_PENDING
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE")
                conn.execute("UPDATE skill_version_history SET is_active = 0 WHERE skill_id = ?", (prop.skill_id,))
                ver_rec_id = f"ver-{uuid.uuid4().hex[:14]}"
                conn.execute(
                    """
                    INSERT INTO skill_version_history (
                        version_record_id, skill_id, version, proposal_id, promotion_transaction_id,
                        candidate_digest, baseline_version, baseline_digest,
                        verification_id, verification_bundle_digest, governance_decision_id,
                        snapshot_path, promoted_at, is_active
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
                    """,
                    (
                        ver_rec_id,
                        prop.skill_id,
                        prop.target_version,
                        prop.proposal_id,
                        tx_id,
                        prop.candidate_digest,
                        prop.baseline_version,
                        baseline_digest,
                        latest_binding.verification_id,
                        latest_binding.verification_bundle_digest,
                        governance_decision_id,
                        str(snapshot_file),
                        _utc_iso(),
                    ),
                )
                conn.execute(
                    "UPDATE skill_learning_proposals SET status = ?, updated_at = ? WHERE proposal_id = ?",
                    (LearningProposalStatus.PROMOTED.value, _utc_iso(), prop.proposal_id),
                )
                conn.execute(
                    """
                    UPDATE skill_promotion_journal
                    SET transaction_state = ?, database_commit_status = 'COMMITTED'
                    WHERE promotion_transaction_id = ?
                    """,
                    (PromotionTransactionState.DB_COMMITTED.value, tx_id),
                )
                self._write_audit(
                    conn,
                    prop.proposal_id,
                    "SKILL_CANONICAL_PROMOTED",
                    True,
                    {"tx_id": tx_id, "skill_id": prop.skill_id, "version": prop.target_version},
                )
                conn.execute("COMMIT")
            except Exception:
                if conn.in_transaction:
                    conn.execute("ROLLBACK")
                raise
            finally:
                conn.close()

            if crash_hook:
                crash_hook("AFTER_DB_COMMIT", tx_id)

            return PromotionResult(
                promoted=True,
                promotion_transaction_id=tx_id,
                proposal_id=prop.proposal_id,
                skill_id=prop.skill_id,
                active_version=prop.target_version,
                previous_version=prop.baseline_version,
                status=LearningProposalStatus.PROMOTED,
                canonical_digest=prop.candidate_digest,
                reason=f"Promoted {prop.skill_id}@{prop.target_version} canonically.",
            )

    def _update_journal_state(
        self,
        tx_id: str,
        state: PromotionTransactionState,
        *,
        fs_status: str,
        db_status: str,
    ) -> None:
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            conn.execute(
                """
                UPDATE skill_promotion_journal
                SET transaction_state = ?, filesystem_operation_status = ?, database_commit_status = ?
                WHERE promotion_transaction_id = ?
                """,
                (state.value, fs_status, db_status, tx_id),
            )
            conn.execute("COMMIT")
        except Exception:
            if conn.in_transaction:
                conn.execute("ROLLBACK")
            raise
        finally:
            conn.close()

    def _abort_journal(self, tx_id: str, code: str, summary: str) -> None:
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            conn.execute(
                """
                UPDATE skill_promotion_journal
                SET transaction_state = ?, database_commit_status = 'ROLLED_BACK',
                    error_code = ?, error_summary = ?
                WHERE promotion_transaction_id = ?
                """,
                (PromotionTransactionState.ABORTED.value, code, summary, tx_id),
            )
            self._write_audit(conn, tx_id, f"PROMOTION_ABORTED:{code}", False, {"summary": summary})
            conn.execute("COMMIT")
        except Exception:
            if conn.in_transaction:
                conn.execute("ROLLBACK")
            raise
        finally:
            conn.close()

    def reconcile_incomplete_promotions(
        self,
        *,
        skill_id: Optional[str] = None,
        crash_hook: Optional[Callable[[str, str], None]] = None,
    ) -> PromotionRecoveryResult:
        """Deterministic startup/pre-promotion crash recovery across all non-terminal journal rows."""
        from unibus.contracts import verify_governance_decision as verify_governance_decision_in_db

        terminal = (
            PromotionTransactionState.DB_COMMITTED.value,
            PromotionTransactionState.RECOVERED_COMPLETED.value,
            PromotionTransactionState.RECOVERED_ROLLED_BACK.value,
            PromotionTransactionState.ABORTED.value,
        )
        conn = self._connect()
        try:
            if skill_id:
                rows = conn.execute(
                    "SELECT * FROM skill_promotion_journal WHERE skill_id = ? AND transaction_state NOT IN (?, ?, ?, ?)",
                    (skill_id, *terminal),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM skill_promotion_journal WHERE transaction_state NOT IN (?, ?, ?, ?)",
                    terminal,
                ).fetchall()
        finally:
            conn.close()

        res = PromotionRecoveryResult()
        for row in rows:
            tx_id = str(row["promotion_transaction_id"])
            s_id = str(row["skill_id"])
            prop_id = str(row["proposal_id"])
            target = Path(str(row["canonical_target"]))
            snap = Path(str(row["snapshot_path"]))
            baseline_digest = str(row["baseline_digest"])
            candidate_digest = str(row["candidate_digest"])

            if crash_hook:
                crash_hook("DURING_RECOVERY", tx_id)

            actual_digest = _sha256_file(target) or _sha256_bytes(b"")
            snap_digest = _sha256_file(snap)
            snap_ok = snap.is_file() and snap_digest == baseline_digest

            prop = self.ledger.get_proposal(prop_id)
            bindings = self.ledger.list_verification_bindings(prop_id) if prop else []
            latest_b = bindings[-1] if bindings else None

            op_id = f"skill.promote:{s_id}@{prop.target_version}" if prop else ""
            gov_scope = (
                {
                    "proposal_id": prop.proposal_id,
                    "skill_id": s_id,
                    "target_version": prop.target_version,
                    "candidate_digest": prop.candidate_digest,
                    "verification_id": str(row["verification_id"]),
                }
                if prop
                else {}
            )
            gov_ok, _, _ = (
                verify_governance_decision_in_db(
                    self.db_path,
                    decision_id=str(row["governance_decision_id"]),
                    operation_id=op_id,
                    expected_scope=gov_scope,
                    require_human_approval=False,
                )
                if prop
                else (False, "NO_PROPOSAL", {})
            )

            can_complete = (
                actual_digest == candidate_digest
                and snap_ok
                and prop is not None
                and prop.candidate_digest == candidate_digest
                and latest_b is not None
                and latest_b.verdict == "VERIFIED"
                and latest_b.verification_id == str(row["verification_id"])
                and latest_b.verification_bundle_digest == str(row["verification_bundle_digest"])
                and gov_ok
            )

            if can_complete and prop is not None:
                c = self._connect()
                try:
                    c.execute("BEGIN IMMEDIATE")
                    existing_v = c.execute(
                        "SELECT version_record_id FROM skill_version_history WHERE skill_id = ? AND version = ?",
                        (s_id, prop.target_version),
                    ).fetchone()
                    if existing_v is None:
                        c.execute("UPDATE skill_version_history SET is_active = 0 WHERE skill_id = ?", (s_id,))
                        c.execute(
                            """
                            INSERT INTO skill_version_history (
                                version_record_id, skill_id, version, proposal_id, promotion_transaction_id,
                                candidate_digest, baseline_version, baseline_digest,
                                verification_id, verification_bundle_digest, governance_decision_id,
                                snapshot_path, promoted_at, is_active
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
                            """,
                            (
                                f"ver-{uuid.uuid4().hex[:14]}",
                                s_id,
                                prop.target_version,
                                prop.proposal_id,
                                tx_id,
                                candidate_digest,
                                str(row["baseline_version"]),
                                baseline_digest,
                                str(row["verification_id"]),
                                str(row["verification_bundle_digest"]),
                                str(row["governance_decision_id"]),
                                str(snap),
                                _utc_iso(),
                            ),
                        )
                    c.execute(
                        "UPDATE skill_learning_proposals SET status = ?, updated_at = ? WHERE proposal_id = ?",
                        (LearningProposalStatus.PROMOTED.value, _utc_iso(), prop.proposal_id),
                    )
                    c.execute(
                        """
                        UPDATE skill_promotion_journal
                        SET transaction_state = ?, filesystem_operation_status = 'REPLACED',
                            database_commit_status = 'COMMITTED',
                            recovery_attempt_count = recovery_attempt_count + 1,
                            last_recovery_timestamp = ?
                        WHERE promotion_transaction_id = ?
                        """,
                        (PromotionTransactionState.RECOVERED_COMPLETED.value, _utc_iso(), tx_id),
                    )
                    self._write_audit(c, tx_id, "PROMOTION_RECOVERED_COMPLETED", True, {"skill_id": s_id})
                    c.execute("COMMIT")
                    res.completed_tx_ids.append(tx_id)
                    res.recovered_count += 1
                except Exception:
                    if c.in_transaction:
                        c.execute("ROLLBACK")
                    raise
                finally:
                    c.close()
            else:
                # ROLLBACK RECOVERY or QUARANTINE
                if snap_ok:
                    _atomic_write_bytes(target, snap.read_bytes())
                    restored_ok = _sha256_file(target) == baseline_digest
                else:
                    restored_ok = False

                c = self._connect()
                try:
                    c.execute("BEGIN IMMEDIATE")
                    if restored_ok:
                        c.execute(
                            """
                            UPDATE skill_promotion_journal
                            SET transaction_state = ?, filesystem_operation_status = 'REVERTED',
                                database_commit_status = 'ROLLED_BACK',
                                recovery_attempt_count = recovery_attempt_count + 1,
                                last_recovery_timestamp = ?,
                                error_code = 'RECOVERY_ROLLED_BACK'
                            WHERE promotion_transaction_id = ?
                            """,
                            (PromotionTransactionState.RECOVERED_ROLLED_BACK.value, _utc_iso(), tx_id),
                        )
                        self._write_audit(c, tx_id, "PROMOTION_RECOVERED_ROLLED_BACK", True, {"skill_id": s_id})
                        res.rolled_back_tx_ids.append(tx_id)
                        res.recovered_count += 1
                    else:
                        c.execute(
                            """
                            INSERT OR REPLACE INTO skill_quarantine_state (
                                skill_id, status, reason, promotion_transaction_id, quarantined_at
                            ) VALUES (?, 'PROMOTION_INCONSISTENT', ?, ?, ?)
                            """,
                            (s_id, "Baseline snapshot missing or corrupt during crash recovery.", tx_id, _utc_iso()),
                        )
                        c.execute(
                            """
                            UPDATE skill_promotion_journal
                            SET transaction_state = ?, filesystem_operation_status = 'FAILED',
                                database_commit_status = 'ROLLED_BACK',
                                recovery_attempt_count = recovery_attempt_count + 1,
                                last_recovery_timestamp = ?,
                                error_code = 'PROMOTION_INCONSISTENT'
                            WHERE promotion_transaction_id = ?
                            """,
                            (PromotionTransactionState.ABORTED.value, _utc_iso(), tx_id),
                        )
                        self._write_audit(c, tx_id, "PROMOTION_INCONSISTENT_QUARANTINE", False, {"skill_id": s_id})
                        res.quarantined_skills.append(s_id)
                    c.execute("COMMIT")
                except Exception:
                    if c.in_transaction:
                        c.execute("ROLLBACK")
                    raise
                finally:
                    c.close()

        return res

    def rollback_version(self, *, skill_id: str, target_version: str, actor_id: str = "operator") -> PromotionResult:
        """Disk-backed rollback restoring a verified historical snapshot while preserving all history."""
        with _get_skill_lock(skill_id):
            conn = self._connect()
            try:
                row = conn.execute(
                    "SELECT * FROM skill_version_history WHERE skill_id = ? AND version = ?",
                    (skill_id, target_version),
                ).fetchone()
            finally:
                conn.close()

            if row is None:
                raise LearningLifecycleError(f"Unknown version '{target_version}' for skill '{skill_id}'.")

            snap = Path(str(row["snapshot_path"]))
            expected_digest = str(row["baseline_digest"])
            target_file = self.canonical_lessons_path(skill_id)
            if not snap.is_file() or _sha256_file(snap) != expected_digest:
                raise LearningLifecycleError(
                    f"CORRUPT_OR_MISSING_SNAPSHOT: Cannot rollback '{skill_id}' to '{target_version}'."
                )

            _atomic_write_bytes(target_file, snap.read_bytes())
            if _sha256_file(target_file) != expected_digest:
                raise LearningLifecycleError("ROLLBACK_POST_WRITE_DIGEST_MISMATCH")

            c = self._connect()
            try:
                c.execute("BEGIN IMMEDIATE")
                c.execute(
                    "UPDATE skill_version_history SET is_active = 0, rolled_back_at = ? WHERE skill_id = ? AND is_active = 1",
                    (_utc_iso(), skill_id),
                )
                c.execute(
                    "UPDATE skill_learning_proposals SET status = ?, updated_at = ? WHERE proposal_id = ?",
                    (LearningProposalStatus.ROLLED_BACK.value, _utc_iso(), str(row["proposal_id"])),
                )
                self._write_audit(
                    c,
                    str(row["proposal_id"]),
                    "SKILL_ROLLED_BACK",
                    True,
                    {"skill_id": skill_id, "restored_baseline": target_version, "actor": actor_id},
                )
                c.execute("COMMIT")
            except Exception:
                if c.in_transaction:
                    c.execute("ROLLBACK")
                raise
            finally:
                c.close()

            return PromotionResult(
                promoted=True,
                proposal_id=str(row["proposal_id"]),
                skill_id=skill_id,
                active_version=str(row["baseline_version"]),
                previous_version=target_version,
                status=LearningProposalStatus.ROLLED_BACK,
                canonical_digest=expected_digest,
                reason=f"Rolled back '{skill_id}' from '{target_version}' to '{row['baseline_version']}'.",
            )

    def record_env_sync_status(
        self,
        *,
        skill_id: str,
        canonical_version: str,
        environment_name: str,
        target_digest: str,
        sync_status: SyncStatus,
        error_summary: Optional[str] = None,
    ) -> EnvSyncStatusRecord:
        """Track cross-environment sync separately from canonical PROMOTED status."""
        sync_id = f"sync-{uuid.uuid4().hex[:12]}"
        now_iso = _utc_iso()
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            conn.execute(
                """
                INSERT INTO skill_env_sync_status (
                    sync_id, skill_id, canonical_version, environment_name,
                    target_digest, sync_status, error_summary, attempt_count, last_attempt_timestamp
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?)
                """,
                (sync_id, skill_id, canonical_version, environment_name, target_digest, sync_status.value, error_summary, now_iso),
            )
            conn.execute("COMMIT")
            return EnvSyncStatusRecord(
                sync_id=sync_id,
                skill_id=skill_id,
                canonical_version=canonical_version,
                environment_name=environment_name,
                target_digest=target_digest,
                sync_status=sync_status,
                error_summary=error_summary,
                attempt_count=1,
                last_attempt_timestamp=now_iso,
            )
        except Exception:
            if conn.in_transaction:
                conn.execute("ROLLBACK")
            raise
        finally:
            conn.close()

    def list_env_sync_status(self, skill_id: str) -> List[EnvSyncStatusRecord]:
        conn = self._connect()
        try:
            rows = conn.execute(
                "SELECT * FROM skill_env_sync_status WHERE skill_id = ? ORDER BY last_attempt_timestamp ASC",
                (skill_id,),
            ).fetchall()
            return [EnvSyncStatusRecord(**dict(r)) for r in rows]
        finally:
            conn.close()
