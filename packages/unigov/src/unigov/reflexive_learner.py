"""
UniGov 2.0 Organ 5: Episodic Learning & Reflexive Rule Synthesizer Engine.
Implements Law-STARK: records execution and compiler failures, clusters recurring error
patterns, and autonomously synthesizes new candidate invariant rules via UniEvolve (2-Phase Commit).
"""

import hashlib
import json
import logging
import math
import re
import sqlite3
import threading
from enum import Enum
from pathlib import Path
from datetime import datetime, timezone
from typing import Dict, List, Optional, Set, Tuple, Any
from pydantic import BaseModel, Field, ValidationError

logger = logging.getLogger(__name__)

REFLEXIVE_SCHEMA_VERSION = 1
_HALF_LIFE_DAYS = 14.0
_DECAY_LAMBDA = math.log(2.0) / (_HALF_LIFE_DAYS * 86400.0)

_SEVERITY_WEIGHTS: Dict[str, float] = {
    "RESOURCE_LEAK": 1.3,
    "SYNTAX_ERROR": 1.2,
    "TYPE_ERROR": 1.1,
    "TEST_ASSERTION_FAILURE": 1.0,
    "MISSING_IMPORT": 1.0,
    "TIMEOUT": 0.9,
    "UNKNOWN": 0.8,
}

_RE_TMP_PATH = re.compile(r"/tmp/[^\s:'\"]+")
_RE_UUID = re.compile(r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b")
_RE_HEX = re.compile(r"\b0x[0-9a-fA-F]+\b")
_RE_ISO_TS = re.compile(r"\b\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:?\d{2})?\b")
_RE_LINE_NUM = re.compile(r"(?:(?<=:)\d+\b|\bline\s+\d+\b)", re.IGNORECASE)
_RE_PARAM_ID = re.compile(r"\[[^\]]{1,64}\]")


def normalize_structural_frame(
    category: "ErrorCategory",
    file_path: str,
    error_message: str,
) -> Tuple[str, str, str]:
    """Extract canonical structural frame: (exception_type, module_symbol, normalized_message_template)."""
    msg = error_message.strip()
    msg = _RE_TMP_PATH.sub("<TMP_PATH>", msg)
    msg = _RE_UUID.sub("<UUID>", msg)
    msg = _RE_HEX.sub("<HEX>", msg)
    msg = _RE_ISO_TS.sub("<TS>", msg)
    msg = _RE_LINE_NUM.sub("<LINE>", msg)
    msg = _RE_PARAM_ID.sub("[<PARAM>]", msg)
    normalized_template = " ".join(msg.split()[:20])

    exc_match = re.search(r"\b([A-Z][A-Za-z0-9]*(?:Error|Exception|Failure|Warning))\b", error_message)
    exception_type = exc_match.group(1) if exc_match else category.value

    norm_path = file_path.strip().replace("\\", "/")
    module_symbol = Path(norm_path).stem if norm_path else "unknown_module"
    return (exception_type, module_symbol, normalized_template)


def _shingles(text: str, k: int = 3) -> Set[str]:
    tokens = re.findall(r"[a-z0-9_<>]+", text.lower())
    if not tokens:
        return set()
    if len(tokens) < k:
        return {" ".join(tokens)}
    return {" ".join(tokens[i : i + k]) for i in range(len(tokens) - k + 1)}


def jaccard_shingle_similarity(a: str, b: str, k: int = 3) -> float:
    """Compute Jaccard similarity J(A, B) = |A ∩ B| / |A ∪ B| over k-token shingles."""
    sa = _shingles(a, k=k)
    sb = _shingles(b, k=k)
    if not sa or not sb:
        return 0.0
    return len(sa & sb) / float(len(sa | sb))


def compute_decay_salience(
    episodes: List["ErrorEpisode"],
    *,
    now: Optional[datetime] = None,
    half_life_days: float = _HALF_LIFE_DAYS,
) -> float:
    """Compute Exponential Time-Decay Salience S(c, t) = sum w_sev(e) * exp(-lambda * (t - t_e))."""
    ref_now = now or datetime.now(timezone.utc)
    lam = math.log(2.0) / (max(0.1, half_life_days) * 86400.0)
    total = 0.0
    for ep in episodes:
        w = _SEVERITY_WEIGHTS.get(ep.category.value, 1.0)
        try:
            ts = datetime.fromisoformat(ep.occurred_at.replace("Z", "+00:00"))
            if ts.tzinfo is None:
                ts = ts.replace(tzinfo=timezone.utc)
            age_sec = max(0.0, (ref_now - ts).total_seconds())
        except ValueError:
            age_sec = 0.0
        total += w * math.exp(-lam * age_sec)
    return round(total, 6)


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
    salience_score: float = 0.0
    status: str = "PENDING_APPROVAL"  # Protected by UniEvolve Lock 3
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class FaultTarget(BaseModel):
    """Ranked fault localization target fusing Ochiai, decay salience, and blast-radius damping."""

    rule_id: str
    error_signature: str
    file_path: str
    ochiai_score: float
    decay_salience: float
    blast_radius: int = 0
    target_score: float
    episode_count: int
    remediation_hint: str = ""


def rank_fault_targets(
    episodes: List[ErrorEpisode],
    *,
    module_profiles: Optional[Dict[str, Dict[str, Any]]] = None,
    pass_counts_by_file: Optional[Dict[str, int]] = None,
    min_score: float = 0.35,
    now: Optional[datetime] = None,
) -> List[FaultTarget]:
    """Rank fault targets using Ochiai similarity, decay salience, and blast-radius damping."""
    if not episodes:
        return []
    profiles = module_profiles or {}
    passes = pass_counts_by_file or {}

    by_sig_file: Dict[Tuple[str, str], List[ErrorEpisode]] = {}
    total_by_file: Dict[str, int] = {}
    for ep in episodes:
        fp = ep.file_path.strip().replace("\\", "/")
        if not fp:
            continue
        by_sig_file.setdefault((ep.error_signature, fp), []).append(ep)
        total_by_file[fp] = total_by_file.get(fp, 0) + 1

    total_eps = len(episodes)
    targets: List[FaultTarget] = []
    for (sig, fp), group in by_sig_file.items():
        prof = profiles.get(fp, {})
        if bool(prof.get("is_immutable_kernel", False)):
            continue
        blast = int(prof.get("transitive_blast_radius", 0))
        has_tests = bool(prof.get("has_tests", True))
        if blast >= 3 and not has_tests:
            continue

        e_f = len(group)
        n_f = max(0, total_eps - e_f)
        e_p = max(0, int(passes.get(fp, 0)))
        denom = math.sqrt((e_f + n_f) * (e_f + e_p) + 1e-9)
        ochiai = e_f / denom if denom > 0.0 else 0.0

        salience = compute_decay_salience(group, now=now)
        norm_salience = 1.0 - math.exp(-salience / 2.0)
        damping = 1.0 / (1.0 + 0.25 * math.log1p(max(0, blast)))
        score = round((0.6 * ochiai + 0.4 * norm_salience) * damping, 6)
        if score < min_score:
            continue

        first = group[0]
        targets.append(
            FaultTarget(
                rule_id=f"INV-AUTO-{sig.upper()}",
                error_signature=sig,
                file_path=fp,
                ochiai_score=round(ochiai, 6),
                decay_salience=salience,
                blast_radius=blast,
                target_score=score,
                episode_count=e_f,
                remediation_hint=f"Prevent recurring {first.category.value}: {first.error_message[:60]}",
            )
        )

    targets.sort(key=lambda t: (-t.target_score, -t.decay_salience, -t.episode_count, t.file_path))
    return targets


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
        raw_clean_msg = " ".join(error_message.strip().split()[:20])
        norm_path = file_path.strip()
        exc_type, _mod_sym, norm_template = normalize_structural_frame(category, norm_path, error_message)
        sig = hashlib.sha256(f"{category.value}:{exc_type}:{norm_template}".encode("utf-8")).hexdigest()[:12]
        content_hash = self._compute_content_hash(category, norm_path, raw_clean_msg)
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
                error_message=norm_template,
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

    def cluster_and_synthesize_rules(
        self,
        recurrence_threshold: int = 3,
        *,
        min_salience: Optional[float] = None,
        jaccard_threshold: float = 0.70,
        now: Optional[datetime] = None,
    ) -> List[CandidateInvariantRule]:
        """Clusters recurring error frames via exact signature + Jaccard >= 0.70 and decay salience."""
        effective_min_salience = (
            min_salience
            if min_salience is not None
            else (2.0 if recurrence_threshold >= 3 else float(recurrence_threshold) * 0.8)
        )

        # Group by canonical signature first, then merge near-identical frames (same category & module) via Jaccard >= 0.70.
        raw_clusters: Dict[str, List[ErrorEpisode]] = {}
        for ep in self.episodes:
            raw_clusters.setdefault(ep.error_signature, []).append(ep)

        merged_clusters: List[Tuple[str, List[ErrorEpisode]]] = []
        for sig, eps in raw_clusters.items():
            rep = eps[0]
            placed = False
            for _, existing_eps in merged_clusters:
                anchor = existing_eps[0]
                if (
                    anchor.category == rep.category
                    and jaccard_shingle_similarity(anchor.error_message, rep.error_message) >= jaccard_threshold
                ):
                    existing_eps.extend(eps)
                    placed = True
                    break
            if not placed:
                merged_clusters.append((sig, list(eps)))

        candidate_rules: List[CandidateInvariantRule] = []
        for sig, cluster in merged_clusters:
            salience = compute_decay_salience(cluster, now=now)
            if len(cluster) >= recurrence_threshold and salience >= effective_min_salience:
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
                    salience_score=salience,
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
