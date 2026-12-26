"""UF-MA-02 Promotion Transaction Models, Schema, Locking & Atomic File Helpers."""

from __future__ import annotations

import hashlib
import logging
import os
import sqlite3
import threading
import uuid
from datetime import datetime, timezone
from enum import StrEnum
from pathlib import Path
from typing import Dict, List, Optional

from pydantic import BaseModel, Field

from uniskill.learning_lifecycle import (
    LearningProposalStatus,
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


