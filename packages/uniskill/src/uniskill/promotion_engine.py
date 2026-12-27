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

import json
import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional

from uniskill.learning_lifecycle import (
    LearningLifecycleError,
    LearningProposalLedger,
)
from uniskill.promotion_models import (
    PROMOTION_SCHEMA_VERSION,
    EnvSyncStatusRecord,
    PromotionJournalRecord,
    PromotionRecoveryResult,
    PromotionResult,
    PromotionTransactionState,
    SkillVersionRecord,
    SyncStatus,
    _atomic_write_bytes,
    _get_skill_lock,
    _sha256_bytes,
    _sha256_file,
    _utc_iso,
    ensure_promotion_schema,
)
from uniskill.promotion_recovery import _PromotionRecoveryMixin
from uniskill.promotion_tx import _PromotionTxMixin

__all__ = [
    "PROMOTION_SCHEMA_VERSION",
    "DurablePromotionEngine",
    "EnvSyncStatusRecord",
    "PromotionJournalRecord",
    "PromotionRecoveryResult",
    "PromotionResult",
    "PromotionTransactionState",
    "SkillVersionRecord",
    "SyncStatus",
    "_atomic_write_bytes",
    "_get_skill_lock",
    "_sha256_bytes",
    "_sha256_file",
    "_utc_iso",
    "ensure_promotion_schema",
]


class DurablePromotionEngine(_PromotionTxMixin, _PromotionRecoveryMixin):
    """WP-2 Authoritative Governed Skill Promotion, Crash Recovery & Rollback Engine."""

    def __init__(
        self,
        db_path: Path,
        canonical_root: Path,
        *,
        governance_verifier: Optional[Any] = None,
    ) -> None:
        self.db_path = Path(db_path)
        self.canonical_root = Path(canonical_root).resolve()
        self.canonical_root.mkdir(parents=True, exist_ok=True)
        self._governance_verifier = governance_verifier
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

