"""Stage S1 Negative Controls, AI Math & End-to-End Self-Evolution Verification."""

from __future__ import annotations

import hashlib
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from unigov.evolution import (
    AntiRogueSentinel,
    EvolutionStatus,
    SandboxEvolutionEngine,
)
from unigov.reflexive_learner import ErrorCategory, ReflexiveLearner
from unigov.uf3_contracts import TaskLifecycleMachine, TaskState
from uniskill.learning_telemetry import (
    SkillOutcomeType,
    compute_skill_effectiveness,
    record_skill_outcome,
    select_skill_arm,
)
from uniskill.skill_qualification import (
    ProvenanceRecord,
    RegressionTestEvidence,
    SkillQualificationError,
)
from univerify.assurance_gate import EvidenceItem, EvidenceKind

from uniforge.candidate_proposer import BoundedCandidateProposer, TrustRegionBudget
from uniforge.evolution_orchestrator import EvolutionOrchestrator, UFBMMetrics
from uniforge.learning_pipeline import SkillLearningPipeline
from uniforge.plan_learner import learn_from_plans_and_logs, rank_lessons_bm25_rrf, DistilledLesson


def test_nc1_spoofed_source_tag_blocked_without_db_receipt(tmp_path: Path) -> None:
    """Negative Control #1: Spoofed source_tag='UF_BM_SUITE_RUNNER' without DB receipt is blocked."""
    repo = tmp_path / "repo"
    repo.mkdir()
    target = repo / "app.py"
    target.write_text("def fn(x: int) -> int:\n    return x + 1\n", encoding="utf-8")

    orch = EvolutionOrchestrator(
        repo_root=repo,
        isolation_checker=lambda: {"verified": True, "bwrap_binary": True},
    )
    ev = [
        EvidenceItem(
            evidence_id="ev-spoof-1",
            kind=EvidenceKind.INDEPENDENTLY_VERIFIED,
            revision_id="rev-1",
            source="pytest",
            summary="Synthetic run",
        )
    ]
    res = orch.propose_and_evaluate(
        target_file="app.py",
        candidate_content="def fn(x: int) -> int:\n    return x + 2\n",
        baseline_metrics=UFBMMetrics(retrieval_recall=0.8, token_count=100, latency_ms=20.0, pass_rate=1.0),
        candidate_metrics=UFBMMetrics(retrieval_recall=0.9, token_count=90, latency_ms=10.0, pass_rate=1.0),
        evidence_items=ev,
        expected_revision_id="rev-1",
    )
    assert res.source_tag == "SYNTHETIC_UNVERIFIED"
    spoofed = res.model_copy(update={"source_tag": "UF_BM_SUITE_RUNNER"})
    ok, msg, _ = orch.approve_and_promote(spoofed, human_approved_by="shoeb_ahmad")
    assert ok is False
    assert "receipt" in msg.lower() or "attest" in msg.lower()


def test_nc2_ast_forbidden_imports_and_skip_decorators_blocked(tmp_path: Path) -> None:
    """Negative Control #2: Candidate adding @pytest.mark.skip / sys / os is blocked by AntiRogueSentinel."""
    for bad_src in (
        "import os\ndef ok():\n    return 1\n",
        "import sys\ndef ok():\n    return 1\n",
        "import pytest\n@pytest.mark.skip(reason='bypass')\ndef test_x():\n    assert False\n",
        "def test_inline():\n    pytest.skip('nope')\n",
    ):
        safe, viols = AntiRogueSentinel.inspect_ast_safety(bad_src)
        assert safe is False
        assert len(viols) >= 1

    # Self-protection: governance/evolution files are immutable
    repo = tmp_path / "repo"
    repo.mkdir()
    for protected in (
        "packages/unigov/src/unigov/path_confinement.py",
        "src/uniforge/evolution_orchestrator.py",
        "src/uniforge/plan_learner.py",
        "pyproject.toml",
    ):
        imm, _ = AntiRogueSentinel.is_path_immutable(protected, repo)
        assert imm is True


def test_nc3_plan_learner_lesson_sha256_dedup_and_bm25_rrf(tmp_path: Path) -> None:
    """Negative Control #3: Appending new dev_logs.txt session does NOT re-emit old lesson_sha256 entries."""
    repo = tmp_path / "repo"
    (repo / "PLANNING").mkdir(parents=True)
    (repo / "PLANNING" / "spec.md").write_text(
        "# Spec (2026-12-27)\n"
        "- LAW-001: Always enforce fail-closed verification.\n\n"
        "## Deprecated Stub\n"
        "- Status: DEPRECATED — Never use old stub.\n",
        encoding="utf-8",
    )
    dev_log = repo / "dev_logs.txt"
    dev_log.write_text(
        "## Date: 2026-12-26 — Session 1\n"
        "- INV-S1: Must persist telemetry to repo-local state.db.\n",
        encoding="utf-8",
    )

    first = learn_from_plans_and_logs(repo)
    assert first["new_lessons_count"] >= 2

    # Append a second session to dev_logs.txt
    dev_log.write_text(
        dev_log.read_text(encoding="utf-8")
        + "\n## Date: 2026-12-27 — Session 2\n"
        "- INV-S2: Must verify rollback SHA before restoring snapshot.\n",
        encoding="utf-8",
    )
    second = learn_from_plans_and_logs(repo)
    assert second["new_lessons_count"] == 1
    assert second["lessons"][0]["invariant_id"] == "INV-S2"

    ranked = rank_lessons_bm25_rrf(
        "rollback snapshot SHA",
        [DistilledLesson(**d) for d in second["lessons"]],
        twin_entities=["evolution.py", "rollback"],
    )
    assert len(ranked) == 1
    assert ranked[0][0].invariant_id == "INV-S2"


def test_nc4_multi_hunk_snapshot_and_fail_closed_rollback(tmp_path: Path) -> None:
    """Negative Control #4: Multi-hunk apply+rollback preserves SHA-256; manual edit aborts rollback."""
    repo = tmp_path / "repo"
    repo.mkdir()
    target = repo / "multi.py"
    orig = "def a():\n    return 1\n\ndef b():\n    return 2\n\ndef c():\n    return 3\n"
    cand = "def a():\n    return 10\n\ndef b():\n    return 2\n\ndef c():\n    return 30\n"
    target.write_text(orig, encoding="utf-8")

    engine = SandboxEvolutionEngine(repo)
    prop = engine.evaluate_candidate("multi.py", cand)
    assert prop.status == EvolutionStatus.PENDING_APPROVAL

    # Placeholder actor rejected
    bad_ok, _ = engine.approve_and_apply(prop.proposal_id, human_approved_by="auto", assurance_evidence_id="ev-1")
    assert bad_ok is False

    # Missing assurance rejected
    bad_ok2, _ = engine.approve_and_apply(prop.proposal_id, human_approved_by="shoeb", assurance_evidence_id="ev-1")
    assert bad_ok2 is False

    prop.assurance_passed = True
    prop.assurance_evidence_id = "ev-multi-1"
    engine.ledger.record_proposal(prop)
    ok, _ = engine.approve_and_apply(prop.proposal_id, human_approved_by="shoeb", assurance_evidence_id="ev-multi-1")
    assert ok is True
    assert target.read_text(encoding="utf-8") == cand

    # Manual edit after apply -> rollback MUST fail closed
    target.write_text(cand + "\n# manual edit\n", encoding="utf-8")
    rb_fail, rb_msg = engine.rollback(prop.proposal_id, actor="shoeb")
    assert rb_fail is False
    assert "post-apply modifications" in rb_msg

    # Restore exact candidate -> rollback restores exact original SHA-256
    target.write_text(cand, encoding="utf-8")
    rb_ok, _ = engine.rollback(prop.proposal_id, actor="shoeb")
    assert rb_ok is True
    assert hashlib.sha256(target.read_bytes()).hexdigest() == prop.original_sha256

    # evolution_audit_log is append-only (UPDATE/DELETE blocked by trigger)
    with sqlite3.connect(str(engine.ledger.db_path)) as conn:
        with pytest.raises(sqlite3.DatabaseError, match="append-only"):
            conn.execute("DELETE FROM evolution_audit_log")


def test_nc5_normalization_purity_and_decay_salience(tmp_path: Path) -> None:
    """Negative Control #5: Same bug at different lines merges into 1 cluster; distinct bug stays separate."""
    rl = ReflexiveLearner(storage_dir=tmp_path / "learning")
    rl.record_failure(ErrorCategory.TYPE_ERROR, "src/mod.py", "TypeError: expected int at line 12 (0x7fa01)")
    rl.record_failure(ErrorCategory.TYPE_ERROR, "src/mod.py", "TypeError: expected int at line 45 (0x7fb09)")
    rl.record_failure(ErrorCategory.TYPE_ERROR, "src/mod.py", "TypeError: expected int at line 99 (0x7fc12)")
    rl.record_failure(ErrorCategory.MISSING_IMPORT, "src/mod.py", "ModuleNotFoundError: No module named 'foo_bar'")

    rules = rl.cluster_and_synthesize_rules(recurrence_threshold=3, min_salience=2.0)
    assert len(rules) == 1
    assert rules[0].frequency_count == 3
    assert rules[0].salience_score >= 2.0

    # Stale episodes older than 60 days decay below salience threshold
    old_ts = (datetime.now(timezone.utc) - timedelta(days=60)).isoformat()
    for ep in rl.episodes:
        ep.occurred_at = old_ts
    stale_rules = rl.cluster_and_synthesize_rules(recurrence_threshold=3, min_salience=2.0)
    assert stale_rules == []


def test_nc6_bandit_quarantine_and_fail_closed_learning_pipeline(tmp_path: Path) -> None:
    """Negative Control #6: Wilson 95% LB quarantines failing skills; SkillLearningPipeline fails closed without DB."""
    db_path = tmp_path / ".unigov" / "state.db"
    for _ in range(5):
        record_skill_outcome(db_path, skill_id="bad-skill", outcome=SkillOutcomeType.REGRESSED)
    record_skill_outcome(db_path, skill_id="good-skill", outcome=SkillOutcomeType.APPLIED_CLEAN)
    record_skill_outcome(db_path, skill_id="good-skill", outcome=SkillOutcomeType.HELPFUL_PREVENTED_BUG)

    eff = compute_skill_effectiveness(db_path)
    assert "bad-skill" in eff["quarantined_skills"]
    assert "good-skill" not in eff["quarantined_skills"]
    assert select_skill_arm(db_path, ["bad-skill", "good-skill"], strategy="ucb1") == "good-skill"

    # SkillLearningPipeline without db_path/canonical_root must fail closed
    pipe = SkillLearningPipeline()
    cand = pipe.qualification_gate.register_generated_skill(
        skill_id="good-skill",
        version="1.0.1",
        content="# Skill\nAlways test.\n",
        provenance=ProvenanceRecord(source_type="learned", generator_id="test", source_digest="abc"),
    )
    pipe.submit_regression_evidence(
        cand,
        RegressionTestEvidence(
            evidence_id="ev-1",
            suite_name="test",
            artifact_digest=cand.content_digest,
            passed=True,
            total_tests=1,
            passed_tests=1,
            failed_tests=0,
        ),
    )
    gov = TaskLifecycleMachine(initial_state=TaskState.COMPLETED)
    with pytest.raises(SkillQualificationError, match="db_path and canonical_root"):
        pipe.promote_skill(cand, governance_machine=gov)


def test_trust_region_candidate_proposer_budget(tmp_path: Path) -> None:
    """Trust-region proposer only emits bounded AST-safe candidates and blocks immutable paths."""
    repo = tmp_path / "repo"
    (repo / "src").mkdir(parents=True)
    mod = repo / "src" / "clean_me.py"
    mod.write_text("import json\nimport os\n\ndef add(a: int, b: int) -> int:\n    return a + b\n", encoding="utf-8")

    proposer = BoundedCandidateProposer(repo, budget=TrustRegionBudget())
    cands, _ = proposer.synthesize_candidates("src/clean_me.py")
    assert len(cands) >= 1
    assert "import json" not in cands[0][2]
    assert "import os" not in cands[0][2]
