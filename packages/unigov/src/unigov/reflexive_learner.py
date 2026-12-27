"""
UniGov 2.0 Organ 5: Episodic Learning & Reflexive Rule Synthesizer Engine.
Implements Law-STARK: records execution and compiler failures, clusters recurring error
patterns, and autonomously synthesizes new candidate invariant rules via UniEvolve (2-Phase Commit).
"""

import hashlib
import json
import logging
import sqlite3
import threading
from enum import Enum
from pathlib import Path
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple, Any
from pydantic import BaseModel, Field, ValidationError

logger = logging.getLogger(__name__)

REFLEXIVE_SCHEMA_VERSION = 1


class ErrorCategory(str, Enum):
    SYNTAX_ERROR = "SYNTAX_ERROR"
    TEST_ASSERTION_FAILURE = "TEST_ASSERTION_FAILURE"
    MISSING_IMPORT = "MISSING_IMPORT"
    RESOURCE_LEAK = "RESOURCE_LEAK"
    TYPE_ERROR = "TYPE_ERROR"
    TIMEOUT = "TIMEOUT"
    UNKNOWN = "UNKNOWN"


class ErrorEpisode(BaseModel):
    episode_id: str
    category: ErrorCategory
    file_path: str
    error_signature: str
    error_message: str
    occurred_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class CandidateInvariantRule(BaseModel):
    rule_id: str
    title: str
    target_category: ErrorCategory
    trigger_pattern: str
    remediation_hint: str
    frequency_count: int
    status: str = "PENDING_APPROVAL"  # Protected by UniEvolve Lock 3
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class ReflexiveLearner:
    """
    Learns from past developer errors to autonomously synthesize preventive invariant rules.
    Persists episodes durably in SQLite WAL with content-hash deduplication and corrupt-record resilience.
    """

    def __init__(self, storage_dir: Optional[Path] = None, db_path: Optional[Path] = None):
        self.storage_dir = Path(storage_dir) if storage_dir else Path.home() / ".unigov" / "learning"
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        self.db_path = Path(db_path) if db_path else (self.storage_dir / "reflexive_episodes.db")
        self._lock = threading.RLock()
        self.recovery_errors: List[Dict[str, Any]] = []
        self.episodes: List[ErrorEpisode] = []
        self._episodes_by_hash: Dict[str, ErrorEpisode] = {}
        self._ensure_schema()
        self._load_episodes()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=10.0, isolation_level=None)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA busy_timeout=5000")
        conn.execute("PRAGMA foreign_keys=ON")
        return conn

    def _ensure_schema(self) -> None:
        with self._lock:
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE")
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS reflexive_schema_version (
                        version INTEGER PRIMARY KEY,
                        applied_at TEXT NOT NULL
                    )
                    """
                )
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS reflexive_episodes (
                        seq_id INTEGER PRIMARY KEY AUTOINCREMENT,
                        episode_id TEXT NOT NULL UNIQUE,
                        content_hash TEXT NOT NULL UNIQUE,
                        schema_version INTEGER NOT NULL DEFAULT 1,
                        payload_json TEXT NOT NULL,
                        occurred_at TEXT NOT NULL
                    )
                    """
                )
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS reflexive_recovery_log (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        episode_ref TEXT,
                        error_reason TEXT NOT NULL,
                        raw_snippet TEXT,
                        recorded_at TEXT NOT NULL
                    )
                    """
                )
                row = conn.execute(
                    "SELECT version FROM reflexive_schema_version WHERE version = ?",
                    (REFLEXIVE_SCHEMA_VERSION,),
                ).fetchone()
                if row is None:
                    conn.execute(
                        "INSERT INTO reflexive_schema_version (version, applied_at) VALUES (?, ?)",
                        (REFLEXIVE_SCHEMA_VERSION, datetime.now(timezone.utc).isoformat()),
                    )
                conn.execute("COMMIT")
            except Exception:
                conn.execute("ROLLBACK")
                raise
            finally:
                conn.close()

    @staticmethod
    def _compute_content_hash(category: ErrorCategory, file_path: str, clean_msg: str) -> str:
        canonical = f"{category.value}\x00{file_path.strip()}\x00{clean_msg}"
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    def _load_episodes(self) -> None:
        with self._lock:
            self.episodes = []
            self._episodes_by_hash = {}
            self.recovery_errors = []
            conn = self._connect()
            try:
                rows = conn.execute(
                    "SELECT seq_id, episode_id, content_hash, schema_version, payload_json "
                    "FROM reflexive_episodes ORDER BY seq_id ASC"
                ).fetchall()
                corrupt_entries: List[Tuple[str, str, str]] = []
                for row in rows:
                    sv = int(row["schema_version"])
                    raw_payload = str(row["payload_json"])
                    if sv != REFLEXIVE_SCHEMA_VERSION:
                        corrupt_entries.append(
                            (str(row["episode_id"]), f"UNSUPPORTED_SCHEMA_VERSION:{sv}", raw_payload[:400])
                        )
                        continue
                    try:
                        data = json.loads(raw_payload)
                        ep = ErrorEpisode.model_validate(data)
                    except (ValueError, ValidationError, TypeError) as exc:
                        corrupt_entries.append(
                            (str(row["episode_id"]), f"CORRUPT_EPISODE_PAYLOAD:{exc}", raw_payload[:400])
                        )
                        continue
                    self.episodes.append(ep)
                    self._episodes_by_hash[str(row["content_hash"])] = ep

                if corrupt_entries:
                    now_iso = datetime.now(timezone.utc).isoformat()
                    conn.execute("BEGIN IMMEDIATE")
                    try:
                        for ep_ref, reason, snippet in corrupt_entries:
                            self.recovery_errors.append(
                                {"episode_ref": ep_ref, "error_reason": reason, "raw_snippet": snippet}
                            )
                            conn.execute(
                                "INSERT INTO reflexive_recovery_log (episode_ref, error_reason, raw_snippet, recorded_at) "
                                "VALUES (?, ?, ?, ?)",
                                (ep_ref, reason, snippet, now_iso),
                            )
                        conn.execute("COMMIT")
                    except Exception:
                        conn.execute("ROLLBACK")
                        raise
            finally:
                conn.close()

    def record_failure(
        self,
        category: ErrorCategory,
        file_path: str,
        error_message: str,
    ) -> ErrorEpisode:
        """Records an execution or test failure into durable SQLite WAL episodic memory."""
        clean_msg = " ".join(error_message.strip().split()[:15])
        norm_path = file_path.strip()
        sig = hashlib.sha256(f"{category.value}:{clean_msg}".encode("utf-8")).hexdigest()[:12]
        content_hash = self._compute_content_hash(category, norm_path, clean_msg)
        ep_id = f"ep-{sig}-{content_hash[:8]}"

        with self._lock:
            existing = self._episodes_by_hash.get(content_hash)
            if existing is not None:
                return existing

            ep = ErrorEpisode(
                episode_id=ep_id,
                category=category,
                file_path=norm_path,
                error_signature=sig,
                error_message=clean_msg,
            )
            payload = ep.model_dump_json()

            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE")
                cur = conn.execute(
                    "INSERT INTO reflexive_episodes (episode_id, content_hash, schema_version, payload_json, occurred_at) "
                    "VALUES (?, ?, ?, ?, ?) "
                    "ON CONFLICT(content_hash) DO NOTHING",
                    (ep.episode_id, content_hash, REFLEXIVE_SCHEMA_VERSION, payload, ep.occurred_at),
                )
                if cur.rowcount == 0:
                    row = conn.execute(
                        "SELECT payload_json FROM reflexive_episodes WHERE content_hash = ?",
                        (content_hash,),
                    ).fetchone()
                    conn.execute("COMMIT")
                    if row is not None:
                        persisted = ErrorEpisode.model_validate_json(str(row["payload_json"]))
                        if content_hash not in self._episodes_by_hash:
                            self._episodes_by_hash[content_hash] = persisted
                            self.episodes.append(persisted)
                        return persisted
                    return ep
                conn.execute("COMMIT")
            except Exception:
                conn.execute("ROLLBACK")
                raise
            finally:
                conn.close()

            self._episodes_by_hash[content_hash] = ep
            self.episodes.append(ep)
            return ep

    def cluster_and_synthesize_rules(self, recurrence_threshold: int = 2) -> List[CandidateInvariantRule]:
        """
        Clusters recurring error signatures and autonomously synthesizes candidate invariant rules.
        """
        clusters: Dict[str, List[ErrorEpisode]] = {}
        for ep in self.episodes:
            clusters.setdefault(ep.error_signature, []).append(ep)

        candidate_rules: List[CandidateInvariantRule] = []

        for sig, cluster in clusters.items():
            if len(cluster) >= recurrence_threshold:
                first = cluster[0]
                rule_id = f"INV-AUTO-{sig.upper()}"
                title = f"Autonomous Invariant against {first.category.value}: {first.error_message[:40]}"
                hint = f"Prevent recurring {first.category.value} by adding static AST validation."

                rule = CandidateInvariantRule(
                    rule_id=rule_id,
                    title=title,
                    target_category=first.category,
                    trigger_pattern=first.error_signature,
                    remediation_hint=hint,
                    frequency_count=len(cluster),
                    status="PENDING_APPROVAL",
                )
                candidate_rules.append(rule)

        return candidate_rules


    def propose_skill_lessons(
        self,
        *,
        skill_id: str,
        state_db_path: Path,
        canonical_root: Optional[Path] = None,
        recurrence_threshold: int = 2,
        baseline_version: str = "1.0.0",
        target_version: str = "1.0.1",
    ) -> List[Dict[str, Any]]:
        """WP-3 P2 Bridge: Submit clustered candidate rules as governed WP-1 proposals (never promotes)."""
        from uniskill.learning_lifecycle import (
            EpisodeObservationRef,
            LearningClassification,
            LearningLifecycleError,
            LearningProposalLedger,
        )
        from uniskill.promotion_engine import DurablePromotionEngine

        rules = self.cluster_and_synthesize_rules(recurrence_threshold=recurrence_threshold)
        if not rules:
            return []

        from unigov.governance_approvals import verify_governance_decision_in_db

        ledger = LearningProposalLedger(state_db_path)
        promo_engine = (
            DurablePromotionEngine(
                state_db_path,
                canonical_root,
                governance_verifier=verify_governance_decision_in_db,
            )
            if canonical_root
            else None
        )
        submitted: List[Dict[str, Any]] = []

        for rule in rules:
            matching_eps = [ep for ep in self.episodes if ep.error_signature == rule.trigger_pattern]
            obs_refs = [
                EpisodeObservationRef(
                    episode_id=ep.episode_id,
                    source_component="reflexive_learner",
                    error_category=ep.category.value,
                    failure_signature=ep.error_signature,
                )
                for ep in matching_eps
            ]
            lesson_text = (
                f"### Reflexive Rule {rule.rule_id} ({rule.target_category.value})\n"
                f"- Pattern: {rule.title}\n"
                f"- Remediation: {rule.remediation_hint}\n"
                f"- Observed count: {rule.frequency_count}\n"
            )
            try:
                prop = ledger.create_proposal(
                    skill_id=skill_id,
                    baseline_version=baseline_version,
                    target_version=target_version,
                    candidate_lesson=lesson_text,
                    source_component="reflexive_learner",
                    observations=obs_refs,
                    requested_classification=LearningClassification.CANDIDATE_LESSON,
                )
                if promo_engine is not None:
                    promo_engine.stage_candidate_artifact(prop.proposal_id)
                submitted.append(
                    {
                        "rule_id": rule.rule_id,
                        "proposal_id": prop.proposal_id,
                        "status": prop.status.value,
                        "classification": prop.classification.value,
                        "promoted": False,
                    }
                )
            except LearningLifecycleError as exc:
                submitted.append(
                    {
                        "rule_id": rule.rule_id,
                        "proposal_id": None,
                        "status": "REJECTED",
                        "error": str(exc),
                        "promoted": False,
                    }
                )
        return submitted

    @staticmethod
    def reconcile_rule_statuses(
        rules: List[CandidateInvariantRule],
        *,
        state_db_path: Path,
        proposal_ids_by_rule: Dict[str, str],
    ) -> List[CandidateInvariantRule]:
        """Reconcile in-memory rule status against durable WP-1 proposal status."""
        from uniskill.learning_lifecycle import LearningProposalLedger

        ledger = LearningProposalLedger(state_db_path)
        for rule in rules:
            pid = proposal_ids_by_rule.get(rule.rule_id)
            if pid:
                prop = ledger.get_proposal(pid)
                if prop is not None:
                    rule.status = prop.status.value
        return rules
