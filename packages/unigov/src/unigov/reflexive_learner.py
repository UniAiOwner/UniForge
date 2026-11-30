"""
UniGov 2.0 Organ 5: Episodic Learning & Reflexive Rule Synthesizer Engine.
Implements Law-STARK: records execution and compiler failures, clusters recurring error
patterns, and autonomously synthesizes new candidate invariant rules via UniEvolve (2-Phase Commit).
"""

import hashlib
from enum import Enum
from pathlib import Path
from datetime import datetime, timezone
from typing import Dict, List, Set, Optional, Tuple, Any
from pydantic import BaseModel, Field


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
    """

    def __init__(self, storage_dir: Optional[Path] = None):
        self.storage_dir = Path(storage_dir) if storage_dir else Path.home() / ".unigov" / "learning"
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        self.episodes: List[ErrorEpisode] = []

    def record_failure(
        self,
        category: ErrorCategory,
        file_path: str,
        error_message: str,
    ) -> ErrorEpisode:
        """Records an execution or test failure into episodic memory."""
        # Normalize error signature
        clean_msg = " ".join(error_message.strip().split()[:15])
        sig = hashlib.sha256(f"{category.value}:{clean_msg}".encode("utf-8")).hexdigest()[:12]
        ep_id = f"ep-{sig}-{len(self.episodes) + 1}"

        ep = ErrorEpisode(
            episode_id=ep_id,
            category=category,
            file_path=file_path,
            error_signature=sig,
            error_message=clean_msg,
        )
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
