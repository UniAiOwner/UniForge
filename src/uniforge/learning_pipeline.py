#!/usr/bin/env python3
"""UniForge 3.0 Skill Learning Pipeline (T5.1).

Connects ``UniMemory`` failure/recovery episodes to
``uniskill.skill_qualification.SkillQualificationGate`` and ``UniGov``
``TaskLifecycleMachine`` approval gating so compiled skill drafts start
``UNTRUSTED`` and can only reach ``READY_FOR_GOVERNANCE_PROMOTION`` after
both ``RegressionTestEvidence`` passes and ``UniGov`` approval completes.
"""

from __future__ import annotations

import hashlib
import json

from pathlib import Path
from typing import Optional

from pydantic import BaseModel, Field
from unigov.governance_approvals import verify_governance_decision_in_db
from unigov.uf3_contracts import (
    IllegalLifecycleTransitionError,
    TaskLifecycleMachine,
    TaskState,
)
from unimemory.episodic import EpisodicMemoryManager
from unimemory.models import EpisodicEntry
from uniskill.learning_lifecycle import (
    EpisodeObservationRef,
    LearningClassification,
    LearningProposalLedger,
)
from uniskill.promotion_engine import DurablePromotionEngine
from uniskill.skill_qualification import (
    ProvenanceRecord,
    QualificationDecision,
    RegressionTestEvidence,
    RollbackResult,
    SkillCandidate,
    SkillQualificationError,
    SkillQualificationGate,
    SkillQualificationState,
)

_FAILURE_STATUSES = frozenset({"FAILED", "PARTIAL", "BLOCKED"})


class EpisodeRecoveryPattern(BaseModel):
    """Distilled failure-and-recovery pattern extracted from UniMemory episodes."""

    project: str
    failure_signature: str | None = None
    failure_episode_ids: list[str] = Field(default_factory=list)
    recovery_episode_ids: list[str] = Field(default_factory=list)
    root_cause_lessons: list[str] = Field(default_factory=list)
    recovery_steps: list[str] = Field(default_factory=list)
    source_digest: str


class SkillPromotionReceipt(BaseModel):
    """Structured outcome of governed skill promotion."""

    skill_id: str
    version: str
    content_digest: str
    qualification_state: SkillQualificationState
    governance_state: TaskState
    promoted: bool
    reasons: list[str] = Field(default_factory=list)


def _compute_pattern_digest(
    project: str,
    failure_signature: str | None,
    failure_ids: list[str],
    recovery_ids: list[str],
    lessons: list[str],
    steps: list[str],
) -> str:
    payload = json.dumps(
        {
            "project": project,
            "failure_signature": failure_signature,
            "failure_episode_ids": sorted(failure_ids),
            "recovery_episode_ids": sorted(recovery_ids),
            "root_cause_lessons": lessons,
            "recovery_steps": steps,
        },
        sort_keys=True,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _render_skill_markdown(skill_id: str, pattern: EpisodeRecoveryPattern) -> str:
    lessons = "\n".join(f"- {lesson}" for lesson in pattern.root_cause_lessons) or "- Avoid repeated failure."
    steps = "\n".join(f"- {step}" for step in pattern.recovery_steps) or "- Verify root cause before retry."
    return (
        f"# Skill: {skill_id}\n\n"
        f"Project: {pattern.project}\n"
        f"Failure Signature: {pattern.failure_signature or 'general'}\n\n"
        f"## Root Cause Lessons\n{lessons}\n\n"
        f"## Recovery Steps\n{steps}\n"
    )


class SkillLearningPipeline:
    """Bridges UniMemory episodic recovery traces with UniSkill qualification and UniGov approval."""

    def __init__(
        self,
        episodic_manager: EpisodicMemoryManager | None = None,
        qualification_gate: SkillQualificationGate | None = None,
        *,
        db_path: Optional[Path] = None,
        canonical_root: Optional[Path] = None,
        allow_ephemeral: bool = False,
    ) -> None:
        self.episodic_manager = episodic_manager or EpisodicMemoryManager()
        self.qualification_gate = qualification_gate or SkillQualificationGate()
        self.db_path = Path(db_path) if db_path else None
        self.canonical_root = Path(canonical_root) if canonical_root else None
        self.allow_ephemeral = allow_ephemeral

    def extract_recovery_patterns(
        self,
        project: str,
        *,
        limit: int = 50,
    ) -> list[EpisodeRecoveryPattern]:
        """Extract failure/recovery episode pairs for a project from UniMemory."""
        episodes: list[EpisodicEntry] = self.episodic_manager.list_recent(project=project, limit=limit)
        if not episodes:
            return []

        failures = [ep for ep in episodes if ep.status in _FAILURE_STATUSES]
        recoveries = [ep for ep in episodes if ep.status == "SUCCESS"]

        if not failures:
            return []

        recovery_by_goal: dict[str, list[EpisodicEntry]] = {}
        for rec in recoveries:
            recovery_by_goal.setdefault(rec.goal.strip().lower(), []).append(rec)

        grouped_failures: dict[str, list[EpisodicEntry]] = {}
        for fail in failures:
            key = fail.failure_signature or fail.goal.strip().lower()
            grouped_failures.setdefault(key, []).append(fail)

        patterns: list[EpisodeRecoveryPattern] = []
        for group_key, fail_group in grouped_failures.items():
            failure_ids = [ep.episode_id for ep in fail_group]
            matched_recoveries: list[EpisodicEntry] = []
            for ep in fail_group:
                matched_recoveries.extend(recovery_by_goal.get(ep.goal.strip().lower(), []))

            seen_rec: set[str] = set()
            unique_recoveries: list[EpisodicEntry] = []
            for rec in matched_recoveries:
                if rec.episode_id not in seen_rec:
                    seen_rec.add(rec.episode_id)
                    unique_recoveries.append(rec)

            lessons = [
                ep.root_cause_lesson.strip()
                for ep in (*fail_group, *unique_recoveries)
                if ep.root_cause_lesson.strip()
            ]
            steps = [
                step.strip()
                for rec in unique_recoveries
                for step in rec.steps_taken
                if step.strip()
            ]
            if not steps:
                steps = [
                    step.strip()
                    for ep in fail_group
                    for step in ep.steps_taken
                    if step.strip()
                ]

            sig = fail_group[0].failure_signature or group_key
            rec_ids = [ep.episode_id for ep in unique_recoveries]
            digest = _compute_pattern_digest(project, sig, failure_ids, rec_ids, lessons, steps)
            patterns.append(
                EpisodeRecoveryPattern(
                    project=project,
                    failure_signature=sig,
                    failure_episode_ids=failure_ids,
                    recovery_episode_ids=rec_ids,
                    root_cause_lessons=lessons,
                    recovery_steps=steps,
                    source_digest=digest,
                )
            )
        return patterns

    def compile_skill_draft(
        self,
        *,
        skill_id: str,
        version: str,
        pattern: EpisodeRecoveryPattern,
        generator_id: str = "uniforge.learning_pipeline.v1",
        previous_stable_version: str | None = None,
        previous_stable_digest: str | None = None,
        skill_content: str | None = None,
    ) -> SkillCandidate:
        """Compile a skill draft from a recovery pattern. Always starts ``UNTRUSTED``."""
        content = skill_content if skill_content is not None else _render_skill_markdown(skill_id, pattern)
        provenance = ProvenanceRecord(
            source_type="learned",
            generator_id=generator_id,
            source_digest=pattern.source_digest,
            metadata={
                "project": pattern.project,
                "failure_signature": pattern.failure_signature,
                "failure_episode_ids": pattern.failure_episode_ids,
                "recovery_episode_ids": pattern.recovery_episode_ids,
            },
        )
        return self.qualification_gate.register_generated_skill(
            skill_id=skill_id,
            version=version,
            content=content,
            provenance=provenance,
            previous_stable_version=previous_stable_version,
            previous_stable_digest=previous_stable_digest,
        )

    def submit_regression_evidence(
        self,
        candidate: SkillCandidate,
        evidence: RegressionTestEvidence,
    ) -> SkillCandidate:
        """Record regression test evidence on the candidate via ``SkillQualificationGate``."""
        return self.qualification_gate.record_regression_evidence(candidate, evidence)

    def _advance_governance_if_requested(
        self,
        governance_machine: TaskLifecycleMachine,
        *,
        verification_passed: bool | None,
        acceptance_granted: bool | None,
        actor: str,
    ) -> str | None:
        """Attempt fail-closed governance transitions if flags are explicitly provided."""
        try:
            if (
                governance_machine.state == TaskState.VERIFYING
                and verification_passed is True
            ):
                governance_machine.transition(
                    TaskState.AWAITING_ACCEPTANCE,
                    actor=actor,
                    reason="Skill regression verification passed.",
                    verification_passed=True,
                )
            if (
                governance_machine.state == TaskState.AWAITING_ACCEPTANCE
                and acceptance_granted is True
            ):
                governance_machine.transition(
                    TaskState.COMPLETED,
                    actor=actor,
                    reason="UniGov skill promotion approval granted.",
                    acceptance_granted=True,
                )
        except IllegalLifecycleTransitionError as exc:
            return str(exc)
        return None

    def evaluate_readiness(
        self,
        candidate: SkillCandidate,
        *,
        governance_machine: TaskLifecycleMachine | None = None,
        verification_passed: bool | None = None,
        acceptance_granted: bool | None = None,
        actor: str = "uniforge.learning_pipeline",
    ) -> QualificationDecision:
        """Evaluate whether a candidate may reach ``READY_FOR_GOVERNANCE_PROMOTION``.

        Fails closed unless both ``RegressionTestEvidence`` passes AND
        ``UniGov`` ``TaskLifecycleMachine`` reaches ``TaskState.COMPLETED``.
        """
        if governance_machine is None:
            return QualificationDecision(
                allowed=False,
                state=candidate.state,
                reasons=["Missing UniGov TaskLifecycleMachine approval gate."],
            )

        transition_error = self._advance_governance_if_requested(
            governance_machine,
            verification_passed=verification_passed,
            acceptance_granted=acceptance_granted,
            actor=actor,
        )
        if transition_error is not None:
            return QualificationDecision(
                allowed=False,
                state=candidate.state,
                reasons=[f"UniGov approval gate error: {transition_error}"],
            )

        if governance_machine.state != TaskState.COMPLETED:
            return QualificationDecision(
                allowed=False,
                state=candidate.state,
                reasons=[
                    ("UniGov approval gate not satisfied: TaskLifecycleMachine state is "
                    f"'{governance_machine.state.value}', expected 'COMPLETED'.")
                ],
            )

        return self.qualification_gate.evaluate_for_promotion(candidate)

    def promote_skill(
        self,
        candidate: SkillCandidate,
        *,
        governance_machine: TaskLifecycleMachine,
        previous_version: str | None = None,
        previous_digest: str | None = None,
        db_path: Optional[Path] = None,
        canonical_root: Optional[Path] = None,
        allow_ephemeral: Optional[bool] = None,
    ) -> SkillPromotionReceipt:
        """Promote a qualified skill after UniGov approval and fail-closed durable persistence."""
        if governance_machine.state != TaskState.COMPLETED:
            raise SkillQualificationError(
                f"Cannot promote skill '{candidate.skill_id}': UniGov state is "
                f"'{governance_machine.state.value}', expected 'COMPLETED'."
            )

        resolved_db = Path(db_path) if db_path else self.db_path
        resolved_root = Path(canonical_root) if canonical_root else self.canonical_root
        ephemeral = self.allow_ephemeral if allow_ephemeral is None else allow_ephemeral

        if (resolved_db is None or resolved_root is None) and not ephemeral:
            raise SkillQualificationError(
                f"Cannot promote skill '{candidate.skill_id}': db_path and canonical_root are required "
                "(no silent RAM-only promotion allowed)."
            )

        promoted = self.qualification_gate.mark_promoted(
            candidate,
            previous_version=previous_version,
            previous_digest=previous_digest,
        )

        if resolved_db is not None and resolved_root is not None:
            ledger = LearningProposalLedger(resolved_db)
            obs = [
                EpisodeObservationRef(
                    episode_id=f"pipe-{promoted.content_digest[:12]}",
                    source_component="uniforge.runtime",
                    error_category="LEARNED_SKILL",
                    failure_signature=promoted.skill_id,
                )
            ]
            ledger.create_proposal(
                skill_id=promoted.skill_id,
                baseline_version=previous_version or "1.0.0",
                target_version=promoted.version,
                candidate_lesson=promoted.content,
                source_component="uniforge.runtime",
                observations=obs,
                requested_classification=LearningClassification.CANDIDATE_LESSON,
            )
            DurablePromotionEngine(
                resolved_db,
                resolved_root,
                governance_verifier=verify_governance_decision_in_db,
            )

        return SkillPromotionReceipt(
            skill_id=promoted.skill_id,
            version=promoted.version,
            content_digest=promoted.content_digest,
            qualification_state=promoted.state,
            governance_state=governance_machine.state,
            promoted=promoted.state == SkillQualificationState.PROMOTED,
            reasons=[],
        )

    def rollback_on_regression(
        self,
        candidate: SkillCandidate,
        *,
        reason: str,
        quarantine: bool = True,
    ) -> RollbackResult:
        """Roll back and optionally quarantine a regressed skill candidate."""
        return self.qualification_gate.rollback_on_regression(
            candidate,
            reason=reason,
            quarantine=quarantine,
        )
