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
from unigov.reflexive_learner import ErrorCategory, ReflexiveLearner, rank_fault_targets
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

from uniforge.candidate_proposer import (
    BoundedCandidateProposer,
    TrustRegionBudget,
    _parse_and_apply_unified_patch,
    check_generalization_gap,
    compute_complexity_report,
    compute_mdl_loss,
)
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
    ok, _ = engine.approve_and_apply(
        prop.proposal_id,
        human_approved_by="shoeb",
        assurance_evidence_id="ev-multi-1",
        require_runner_receipt=False,
    )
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


def test_gap1_ochiai_fault_ranking_and_blast_radius_damping(tmp_path: Path) -> None:
    """Gap 1: Ochiai + Decay + Blast-Radius demotes immutable/untested high-blast modules."""
    rl = ReflexiveLearner(storage_dir=tmp_path / "learning")
    for i in range(4):
        rl.record_failure(ErrorCategory.TYPE_ERROR, "src/target_mod.py", f"TypeError bad arg line {i}")
    rl.record_failure(ErrorCategory.TYPE_ERROR, "src/locked_mod.py", "TypeError locked")
    rl.record_failure(ErrorCategory.TYPE_ERROR, "src/untested_hub.py", "TypeError hub")

    profiles = {
        "src/locked_mod.py": {"is_immutable_kernel": True, "transitive_blast_radius": 0, "has_tests": True},
        "src/untested_hub.py": {"is_immutable_kernel": False, "transitive_blast_radius": 5, "has_tests": False},
        "src/target_mod.py": {"is_immutable_kernel": False, "transitive_blast_radius": 1, "has_tests": True},
    }
    ranked = rank_fault_targets(rl.episodes, module_profiles=profiles)
    assert len(ranked) == 1
    assert ranked[0].file_path == "src/target_mod.py"


def test_gap1_appsec_differential_ast_patch_and_mdl_controls(tmp_path: Path) -> None:
    """Gap 1 AppSec & Scientific controls: differential AST, patch validation, Goodhart gap, MDL tie-breaker."""
    repo = tmp_path / "repo"
    (repo / "src").mkdir(parents=True)
    target = repo / "src" / "calc.py"
    baseline_src = (
        "from pathlib import Path\n\n"
        "def compute(a: int, b: int) -> int:\n"
        "    assert a >= 0\n"
        "    return a + b\n"
    )
    target.write_text(baseline_src, encoding="utf-8")

    # Pre-existing Path import in baseline is allowed if candidate only fixes return value
    clean_cand = baseline_src.replace("return a + b", "return a + b + 1")
    ok_diff, viols_diff = AntiRogueSentinel.inspect_differential_ast_safety(baseline_src, clean_cand)
    assert ok_diff is True, viols_diff

    # Newly added getattr / __subclasses__ is blocked
    gadget_cand = baseline_src.replace("return a + b", "return getattr(a, '__subclasses__', lambda: 0)()")
    ok_gadget, _ = AntiRogueSentinel.inspect_differential_ast_safety(baseline_src, gadget_cand)
    assert ok_gadget is False

    # Silent behavior deletion blocked
    gutted_cand = baseline_src.replace("    assert a >= 0\n    return a + b", "    return 0")
    _, comp_viols = compute_complexity_report(baseline_src, gutted_cand, budget=TrustRegionBudget())
    assert any("ASSERTION_DELETION" in v for v in comp_viols)

    # Small-file (<40 AST nodes) 1-line fix is NOT falsely rejected by D_AST floor
    _, small_viols = compute_complexity_report(baseline_src, clean_cand, budget=TrustRegionBudget())
    assert not any("AST_DIVERGENCE_EXCEEDED" in v for v in small_viols)

    # Trojan Bidi rejected
    proposer = BoundedCandidateProposer(repo)
    bidi_res = proposer.propose_from_candidate("src/calc.py", candidate_content=clean_cand + "# \u202e\n")
    assert bidi_res["proposed"] is False
    assert any("TROJAN" in r for r in bidi_res["reasons"])

    # Multi-file or header-spoofed unified patch rejected
    bad_patch = "--- a/src/other.py\n+++ b/src/other.py\n@@ -1,1 +1,1 @@\n-x\n+y\n"
    with pytest.raises(ValueError, match="does not match"):
        _parse_and_apply_unified_patch(repo, bad_patch, expected_target="src/calc.py")

    # Goodhart overfitting rejected; MDL Occam tie-breaker prefers smaller diff
    gap_ok, _ = check_generalization_gap(dev_pass_rate=1.0, holdout_pass_rate=0.0, baseline_holdout_pass_rate=0.5)
    assert gap_ok is False
    loss_small = compute_mdl_loss(pass_rate=1.0, latency_ms=10.0, baseline_latency_ms=10.0, ast_divergence=0.02, changed_lines=2)
    loss_large = compute_mdl_loss(pass_rate=1.0, latency_ms=10.0, baseline_latency_ms=10.0, ast_divergence=0.18, changed_lines=20)
    assert loss_small < loss_large


def test_gap1_external_patch_funnel_bwrap_receipt_and_rollback(tmp_path: Path) -> None:
    """Gap 1 E2E: Valid external patch -> bwrap + UFBMSuiteRunner DB receipt -> human approve -> rollback."""
    repo = tmp_path / "repo"
    (repo / "src").mkdir(parents=True)
    target = repo / "src" / "auth.py"
    orig_code = "def verify_auth(token: str) -> bool:\n    # unused line 1\n    # unused line 2\n    return bool(token)\n"
    cand_code = "def verify_auth(token: str) -> bool:\n    return bool(token.strip())\n"
    target.write_text(orig_code, encoding="utf-8")

    import difflib as _difflib
    patch_text = "".join(
        _difflib.unified_diff(
            orig_code.splitlines(keepends=True),
            cand_code.splitlines(keepends=True),
            fromfile="a/src/auth.py",
            tofile="b/src/auth.py",
        )
    )
    patch_path = repo / "fix.patch"
    patch_path.write_text(patch_text, encoding="utf-8")

    proposer = BoundedCandidateProposer(repo)
    res = proposer.propose_from_candidate(patch_file="fix.patch", n_trials=10)
    assert len(res["proposals"]) == 1
    p_info = res["proposals"][0]
    assert p_info["proposal_id"].startswith("evo-")

    # Live file remains untouched before human approval
    assert target.read_text(encoding="utf-8") == orig_code

    # If runner receipt is missing, unconditional require_runner_receipt=True blocks approve_and_apply
    prop = proposer.orchestrator.engine.ledger.get_proposal(p_info["proposal_id"])
    assert prop is not None
    if prop.status == EvolutionStatus.PENDING_APPROVAL:
        assert prop.runner_execution_id is not None
        ok_llm, _ = proposer.orchestrator.engine.approve_and_apply(
            prop.proposal_id,
            human_approved_by="claude",
            assurance_evidence_id=prop.assurance_evidence_id or "",
        )
        assert ok_llm is False

        ok_human, msg_human = proposer.orchestrator.engine.approve_and_apply(
            prop.proposal_id,
            human_approved_by="shoeb",
            assurance_evidence_id=prop.assurance_evidence_id or "",
            require_runner_receipt=True,
        )
        assert ok_human is True, msg_human
        assert target.read_text(encoding="utf-8") == cand_code

        rb_ok, _ = proposer.orchestrator.engine.rollback(prop.proposal_id, actor="shoeb")
        assert rb_ok is True
        assert hashlib.sha256(target.read_bytes()).hexdigest() == prop.original_sha256
