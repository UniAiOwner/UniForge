#!/usr/bin/env python3
"""E2E tests for UniForge 3.0 T5.1 (SkillLearningPipeline) and T5.2 (EvolutionOrchestrator)."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest
from unigov.evolution import EvolutionStatus, EvolutionTarget
from unigov.uf3_contracts import TaskLifecycleMachine, TaskState
from unimemory.db import get_db_connection, run_migrations
from unimemory.episodic import EpisodicMemoryManager
from uniskill.skill_qualification import (
    RegressionTestEvidence,
    SkillQualificationError,
    SkillQualificationState,
)
from univerify.assurance_gate import EvidenceItem, EvidenceKind

from uniforge.evolution_orchestrator import EvolutionOrchestrator, UFBMMetrics
from uniforge.learning_pipeline import SkillLearningPipeline


def _make_episodic_manager(tmp_path: Path) -> EpisodicMemoryManager:
    db_path = tmp_path / "memory.db"
    conn: sqlite3.Connection = get_db_connection(db_path)
    run_migrations(conn)
    return EpisodicMemoryManager(db_conn=conn)


def test_t51_untrusted_skill_cannot_skip_regression_or_unigov_approval(tmp_path: Path) -> None:
    episodic = _make_episodic_manager(tmp_path)
    episodic.record_episode(
        project="demo-proj",
        goal="Fix flaky sqlite lock",
        steps_taken=["run pytest"],
        errors_encountered=["sqlite3.OperationalError: database is locked"],
        root_cause_lesson="Missing busy_timeout pragma on connection",
        status="FAILED",
        episode_id="ep-fail-1",
    )
    episodic.record_episode(
        project="demo-proj",
        goal="Fix flaky sqlite lock",
        steps_taken=["set PRAGMA busy_timeout = 5000", "re-run pytest"],
        errors_encountered=[],
        root_cause_lesson="Always set busy_timeout before WAL queries",
        status="SUCCESS",
        episode_id="ep-rec-1",
    )

    pipeline = SkillLearningPipeline(episodic_manager=episodic)
    patterns = pipeline.extract_recovery_patterns("demo-proj")
    assert len(patterns) == 1
    assert "ep-fail-1" in patterns[0].failure_episode_ids
    assert "ep-rec-1" in patterns[0].recovery_episode_ids

    candidate = pipeline.compile_skill_draft(
        skill_id="skill-sqlite-busy-timeout",
        version="0.1.0",
        pattern=patterns[0],
    )
    # Must always start UNTRUSTED
    assert candidate.state == SkillQualificationState.UNTRUSTED

    # Cannot skip regression evidence or UniGov approval
    decision_no_gov = pipeline.evaluate_readiness(candidate)
    assert decision_no_gov.allowed is False
    assert candidate.state == SkillQualificationState.UNTRUSTED

    gov_machine = TaskLifecycleMachine(initial_state=TaskState.VERIFYING)
    decision_unapproved = pipeline.evaluate_readiness(
        candidate,
        governance_machine=gov_machine,
        verification_passed=False,
        acceptance_granted=False,
    )
    assert decision_unapproved.allowed is False
    assert candidate.state == SkillQualificationState.UNTRUSTED

    with pytest.raises(SkillQualificationError):
        pipeline.promote_skill(candidate, governance_machine=gov_machine)

    # Even with UniGov COMPLETED, missing RegressionTestEvidence must still block
    gov_completed = TaskLifecycleMachine(initial_state=TaskState.VERIFYING)
    decision_missing_ev = pipeline.evaluate_readiness(
        candidate,
        governance_machine=gov_completed,
        verification_passed=True,
        acceptance_granted=True,
    )
    assert gov_completed.state == TaskState.COMPLETED
    assert decision_missing_ev.allowed is False
    assert candidate.state == SkillQualificationState.UNTRUSTED

    # Submit passing RegressionTestEvidence -> READY_FOR_GOVERNANCE_PROMOTION -> PROMOTED
    pipeline.submit_regression_evidence(
        candidate,
        RegressionTestEvidence(
            evidence_id="ev-reg-1",
            suite_name="uf3-skill-regression",
            artifact_digest=candidate.content_digest,
            passed=True,
            total_tests=4,
            passed_tests=4,
            failed_tests=0,
        ),
    )
    decision_ready = pipeline.evaluate_readiness(
        candidate,
        governance_machine=gov_completed,
    )
    assert decision_ready.allowed is True
    assert decision_ready.state == SkillQualificationState.READY_FOR_GOVERNANCE_PROMOTION
    assert candidate.state == SkillQualificationState.READY_FOR_GOVERNANCE_PROMOTION

    receipt = pipeline.promote_skill(
        candidate,
        governance_machine=gov_completed,
        previous_version="0.0.1",
        previous_digest="prev-digest-001",
        allow_ephemeral=True,
    )
    assert receipt.promoted is True
    assert receipt.qualification_state == SkillQualificationState.PROMOTED
    assert receipt.governance_state == TaskState.COMPLETED


def test_t52_evolution_promotes_when_uf_bm_improves_and_assurance_passes(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    target = repo / "optimizer.py"
    original_code = "def compute(x: int) -> int:\n    total = 0\n    for i in range(x):\n        total += i\n    return total\n"
    candidate_code = "def compute(x: int) -> int:\n    return (x * (x - 1)) // 2\n"
    target.write_text(original_code, encoding="utf-8")

    orchestrator = EvolutionOrchestrator(
        repo_root=repo,
        ledger_db=repo / ".unigov" / "evolution.db",
        isolation_checker=lambda: {"verified": True, "bwrap_binary": True, "userns_uid_isolation": True},
    )

    baseline = UFBMMetrics(
        retrieval_recall=0.82,
        token_count=1200,
        latency_ms=42.0,
        pass_rate=0.95,
        test_pass_count=10,
    )
    improved = UFBMMetrics(
        retrieval_recall=0.90,
        token_count=950,
        latency_ms=18.0,
        pass_rate=1.0,
        test_pass_count=10,
    )
    evidence = [
        EvidenceItem(
            evidence_id="ev-ind-1",
            kind=EvidenceKind.INDEPENDENTLY_VERIFIED,
            revision_id="rev-uf3-001",
            source="univerify.pytest",
            summary="All 10 UF-BM benchmarks passed with improved latency and recall.",
        )
    ]

    eval_res = orchestrator.propose_and_evaluate(
        target_file="optimizer.py",
        candidate_content=candidate_code,
        baseline_metrics=baseline,
        candidate_metrics=improved,
        target_metric=EvolutionTarget.LATENCY,
        evidence_items=evidence,
        expected_revision_id="rev-uf3-001",
    )
    assert eval_res.isolation_verified is True
    assert eval_res.improved is True
    assert eval_res.assurance_result is not None
    assert eval_res.assurance_result.passed is True
    assert eval_res.proposal.status == EvolutionStatus.PENDING_APPROVAL

    # Live file must still be untouched before explicit promotion
    assert target.read_text(encoding="utf-8") == original_code

    ok, _msg, promoted_res = orchestrator.approve_and_promote(
        eval_res,
        human_approved_by="shoeb_ahmad",
        allow_synthetic_unverified=True,
    )
    assert ok is True
    assert promoted_res.promoted is True
    assert promoted_res.proposal.status == EvolutionStatus.APPLIED
    assert target.read_text(encoding="utf-8") == candidate_code

    # Verify single SandboxEvolutionEngine ledger holds the UF-BM metrics
    stored = orchestrator.engine.ledger.get_proposal(promoted_res.proposal.proposal_id)
    assert stored is not None
    assert stored.candidate_metrics["retrieval_recall"] == 0.90
    assert stored.candidate_metrics["token_count"] == 950


def test_t52_evolution_rolls_back_cleanly_when_uf_bm_degrades(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    target = repo / "retriever.py"
    original_code = "def fetch(q: str) -> list[str]:\n    return [q]\n"
    candidate_code = "def fetch(q: str) -> list[str]:\n    return [q.strip()]\n"
    target.write_text(original_code, encoding="utf-8")

    orchestrator = EvolutionOrchestrator(
        repo_root=repo,
        ledger_db=repo / ".unigov" / "evolution.db",
        isolation_checker=lambda: {"verified": True, "bwrap_binary": True},
    )

    baseline = UFBMMetrics(
        retrieval_recall=0.88,
        token_count=800,
        latency_ms=25.0,
        pass_rate=0.98,
        test_pass_count=8,
    )
    candidate_ok = UFBMMetrics(
        retrieval_recall=0.92,
        token_count=760,
        latency_ms=20.0,
        pass_rate=0.99,
        test_pass_count=8,
    )
    evidence = [
        EvidenceItem(
            evidence_id="ev-ind-2",
            kind=EvidenceKind.INDEPENDENTLY_VERIFIED,
            revision_id="rev-uf3-002",
            source="univerify.pytest",
            summary="Pre-apply sandbox benchmark passed.",
        )
    ]

    eval_res = orchestrator.propose_and_evaluate(
        target_file="retriever.py",
        candidate_content=candidate_code,
        baseline_metrics=baseline,
        candidate_metrics=candidate_ok,
        target_metric=EvolutionTarget.TOKEN_ECONOMY,
        evidence_items=evidence,
        expected_revision_id="rev-uf3-002",
    )
    ok, _msg, promoted_res = orchestrator.approve_and_promote(
        eval_res,
        human_approved_by="shoeb_ahmad",
        allow_synthetic_unverified=True,
    )
    assert ok is True
    assert target.read_text(encoding="utf-8") == candidate_code

    # Post-apply UF-BM degradation triggers automatic rollback via SandboxEvolutionEngine
    degraded_post_apply = UFBMMetrics(
        retrieval_recall=0.71,
        token_count=980,
        latency_ms=48.0,
        pass_rate=0.85,
        test_pass_count=8,
    )
    rb_res = orchestrator.verify_post_apply_or_rollback(
        promoted_res.proposal.proposal_id,
        baseline_metrics=baseline,
        post_apply_metrics=degraded_post_apply,
    )
    assert rb_res.rolled_back is True
    assert rb_res.proposal.status == EvolutionStatus.ROLLED_BACK
    assert target.read_text(encoding="utf-8") == original_code


def test_h3_uf_bm_paired_trials_bootstrap_wilcoxon_and_small_n_block(tmp_path: Path) -> None:
    from uniforge.uf_bm_runner import UFBMSuiteRunner, UFBMTrialPoint, evaluate_paired_trials

    repo = tmp_path / "repo"
    (repo / "src").mkdir(parents=True)
    (repo / "src" / "auth.py").write_text("def verify_auth(x: str) -> bool:\n    return bool(x)\n", encoding="utf-8")
    (repo / "src" / "ledger.py").write_text("def paise_ledger(a: int) -> int:\n    return a * 100\n", encoding="utf-8")

    b_pts, c_pts, _ = UFBMSuiteRunner.run_paired_trials(repo, repo, n_trials=10, profile="ci")
    assert len(b_pts) == 10
    assert len({p.task_id for p in b_pts}) == 10

    # N < 10 must block promotion
    small_report = evaluate_paired_trials(b_pts[:5], c_pts[:5], profile="ci")
    assert small_report.promote_allowed is False
    assert any("INSUFFICIENT_PAIRED_TRIALS" in r for r in small_report.reasons)

    # N = 10 with consistent statistically significant latency/token improvement promotes cleanly
    base_10 = [
        UFBMTrialPoint(task_id=f"t{i}", seed=100 + i, retrieval_recall=0.80, token_count=1000, latency_ms=40.0 + (i % 3), pass_rate=1.0)
        for i in range(10)
    ]
    cand_10 = [
        UFBMTrialPoint(task_id=f"t{i}", seed=100 + i, retrieval_recall=0.88, token_count=900, latency_ms=22.0 + (i % 2), pass_rate=1.0)
        for i in range(10)
    ]
    ok_report = evaluate_paired_trials(base_10, cand_10, profile="ci")
    assert ok_report.promote_allowed is True
    assert ok_report.metrics["latency_ms"].holm_adjusted_p <= 0.05

    # High SE noisy regression must block promotion (never widen eps)
    noisy_cand = [
        UFBMTrialPoint(
            task_id=f"t{i}",
            seed=100 + i,
            retrieval_recall=0.80,
            token_count=1000,
            latency_ms=10.0 if i % 2 == 0 else 120.0,
            pass_rate=1.0,
        )
        for i in range(10)
    ]
    noisy_report = evaluate_paired_trials(base_10, noisy_cand, profile="ci")
    assert noisy_report.promote_allowed is False

