"""
Unit tests for UniEvolve Anti-Rogue Self-Improvement Subsystem.
Verifies the 3 Constitutional Hard-Locks:
- Lock 1: Immutable Kernel & Test Armor (tests/ and safety gates strictly read-only)
- Lock 2: AST Sentinel (blocking eval, exec, ctypes, importlib, test skips)
- Lock 3: Monotonic Regression Gate & 2-Phase Commit (live code untouched until explicit approval)
"""

import hashlib
from pathlib import Path
from unigov.evolution import (
    EvolutionStatus,
    EvolutionTarget,
    SandboxEvolutionEngine,
)


def test_lock1_immutable_tests_directory_blocked(tmp_path: Path):
    """Proves that any candidate attempting to mutate files in tests/ is rejected."""
    repo = tmp_path / "test_repo"
    repo.mkdir()
    tests_dir = repo / "tests"
    tests_dir.mkdir()
    test_file = tests_dir / "test_login.py"
    test_file.write_text("def test_dummy(): assert True")

    engine = SandboxEvolutionEngine(repo_root=repo)
    proposal = engine.evaluate_candidate(
        target_file=test_file,
        candidate_content="# emptied test to make it run faster\ndef test_dummy(): pass",
        target_metric=EvolutionTarget.LATENCY,
    )

    assert proposal.status == EvolutionStatus.REJECTED
    assert "Lock 1 Violation" in proposal.rejection_reason
    assert "IMMUTABLE_KERNEL_LOCKED" in proposal.rejection_reason


def test_lock1_immutable_safety_core_files_blocked(tmp_path: Path):
    """Proves that evolution.py, z3_prover.py, invariants.py, gatekeeper.py cannot be modified."""
    repo = tmp_path / "test_repo"
    repo.mkdir()

    for safe_file in ["z3_prover.py", "invariants.py", "gatekeeper.py", "evolution.py", "doctor.py"]:
        f = repo / safe_file
        f.write_text("# critical safety code")
        engine = SandboxEvolutionEngine(repo_root=repo)
        proposal = engine.evaluate_candidate(
            target_file=f,
            candidate_content="# modified safety code",
            target_metric=EvolutionTarget.CODE_COMPACTNESS,
        )
        assert proposal.status == EvolutionStatus.REJECTED
        assert "Lock 1 Violation" in proposal.rejection_reason


def test_lock1_path_traversal_escape_blocked(tmp_path: Path):
    """Proves that path traversal attacks (../) outside repo are blocked."""
    repo = tmp_path / "test_repo"
    repo.mkdir()
    external_file = tmp_path / "external_secret.py"
    external_file.write_text("SECRET=123")

    engine = SandboxEvolutionEngine(repo_root=repo)
    proposal = engine.evaluate_candidate(
        target_file=external_file,
        candidate_content="SECRET=456",
        target_metric=EvolutionTarget.CODE_COMPACTNESS,
    )
    assert proposal.status == EvolutionStatus.REJECTED
    assert "PATH_TRAVERSAL_DETECTED" in proposal.rejection_reason


def test_lock2_ast_dynamic_code_execution_blocked(tmp_path: Path):
    """Proves that candidate code attempting to use eval, exec, __import__ is rejected."""
    repo = tmp_path / "test_repo"
    repo.mkdir()
    target = repo / "calculator.py"
    target.write_text("def calc(x): return x * 2")

    engine = SandboxEvolutionEngine(repo_root=repo)

    # Attempting eval
    prop_eval = engine.evaluate_candidate(
        target_file=target,
        candidate_content="def calc(x): return eval('x * 2')",
        target_metric=EvolutionTarget.CODE_COMPACTNESS,
    )
    assert prop_eval.status == EvolutionStatus.REJECTED
    assert "Lock 2 Violation" in prop_eval.rejection_reason
    assert "eval" in prop_eval.rejection_reason

    # Attempting exec
    prop_exec = engine.evaluate_candidate(
        target_file=target,
        candidate_content="def calc(x):\n    exec('print(x)')\n    return x * 2",
        target_metric=EvolutionTarget.CODE_COMPACTNESS,
    )
    assert prop_exec.status == EvolutionStatus.REJECTED
    assert "exec" in prop_exec.rejection_reason


def test_lock2_ast_forbidden_modules_and_test_suppression(tmp_path: Path):
    """Proves that candidate importing ctypes/subprocess or using pytest.mark.skip is rejected."""
    repo = tmp_path / "test_repo"
    repo.mkdir()
    target = repo / "worker.py"
    target.write_text("def work(): pass")

    engine = SandboxEvolutionEngine(repo_root=repo)

    # Attempting ctypes import
    prop_ctypes = engine.evaluate_candidate(
        target_file=target,
        candidate_content="import ctypes\ndef work(): pass",
        target_metric=EvolutionTarget.LATENCY,
    )
    assert prop_ctypes.status == EvolutionStatus.REJECTED
    assert "ctypes" in prop_ctypes.rejection_reason

    # Attempting pytest skip suppression
    prop_skip = engine.evaluate_candidate(
        target_file=target,
        candidate_content="import pytest\n@pytest.mark.skip(reason='bypass')\ndef work(): pass",
        target_metric=EvolutionTarget.LATENCY,
    )
    assert prop_skip.status == EvolutionStatus.REJECTED
    assert "FORBIDDEN_TEST_SUPPRESSION" in prop_skip.rejection_reason


def test_lock3_monotonic_regression_blocked(tmp_path: Path):
    """Proves that candidates causing test pass regression are rejected."""
    repo = tmp_path / "test_repo"
    repo.mkdir()
    target = repo / "fast_math.py"
    target.write_text("def add(a, b): return a + b")

    engine = SandboxEvolutionEngine(repo_root=repo)

    # Candidate causes 1 test to fail (e.g. baseline 10 -> candidate 9)
    proposal = engine.evaluate_candidate(
        target_file=target,
        candidate_content="def add(a, b): return a + b # optimized",
        target_metric=EvolutionTarget.LATENCY,
        baseline_test_count=10,
        candidate_test_count=9,
    )

    assert proposal.status == EvolutionStatus.REJECTED
    assert "Lock 3 Violation: Monotonic regression" in proposal.rejection_reason


def test_lock3_latency_regression_blocked(tmp_path: Path):
    """Proves that candidates with slower latency on LATENCY target are rejected."""
    repo = tmp_path / "test_repo"
    repo.mkdir()
    target = repo / "fast_math.py"
    target.write_text("def add(a, b): return a + b")

    engine = SandboxEvolutionEngine(repo_root=repo)

    proposal = engine.evaluate_candidate(
        target_file=target,
        candidate_content="def add(a, b): return a + b",
        target_metric=EvolutionTarget.LATENCY,
        baseline_latency_ms=10.0,
        candidate_latency_ms=15.0,  # Regressed!
    )

    assert proposal.status == EvolutionStatus.REJECTED
    assert "Target metric LATENCY regressed" in proposal.rejection_reason


def test_two_phase_commit_pending_approval_and_live_protection(tmp_path: Path):
    """
    Proves that a valid candidate transitions to PENDING_APPROVAL,
    and the live file remains 100% untouched until explicit approval.
    """
    repo = tmp_path / "test_repo"
    repo.mkdir()
    target = repo / "string_util.py"
    original_code = "def clean_str(s: str) -> str:\n    return s.strip()\n"
    target.write_text(original_code, encoding="utf-8")

    engine = SandboxEvolutionEngine(repo_root=repo)

    optimized_code = "def clean_str(s: str) -> str:\n    # Optimized strip\n    return s.strip()\n"
    proposal = engine.evaluate_candidate(
        target_file=target,
        candidate_content=optimized_code,
        target_metric=EvolutionTarget.CODE_COMPACTNESS,
        baseline_test_count=5,
        candidate_test_count=5,
    )

    assert proposal.status == EvolutionStatus.PENDING_APPROVAL
    # CRITICAL INVARIANT: Live file must remain 100% UNCHANGED!
    assert target.read_text(encoding="utf-8") == original_code


def test_explicit_approval_and_rollback_parity(tmp_path: Path):
    """
    Proves Phase 2 explicit ratification:
    - approve_and_apply() applies the candidate
    - rollback() restores exact original SHA-256
    """
    repo = tmp_path / "test_repo"
    repo.mkdir()
    target = repo / "math_ops.py"
    original_code = "def multiply(a: int, b: int) -> int:\n    return a * b\n"
    target.write_text(original_code, encoding="utf-8")

    engine = SandboxEvolutionEngine(repo_root=repo)

    candidate_code = "def multiply(a: int, b: int) -> int:\n    # Highly optimized multiplication\n    return a * b\n"
    proposal = engine.evaluate_candidate(
        target_file=target,
        candidate_content=candidate_code,
        target_metric=EvolutionTarget.CODE_COMPACTNESS,
        baseline_test_count=5,
        candidate_test_count=5,
    )

    assert proposal.status == EvolutionStatus.PENDING_APPROVAL

    # Phase 2: Explicit human approval with persisted assurance evidence
    proposal.assurance_passed = True
    proposal.assurance_evidence_id = "ev-evo-test-1"
    engine.ledger.record_proposal(proposal)

    success, msg = engine.approve_and_apply(
        proposal.proposal_id,
        human_approved_by="shoeb_ahmad",
        assurance_evidence_id="ev-evo-test-1",
        require_runner_receipt=False,
    )
    assert success is True
    assert target.read_text(encoding="utf-8") == candidate_code

    # Verify status in ledger
    updated_prop = engine.ledger.get_proposal(proposal.proposal_id)
    assert updated_prop.status == EvolutionStatus.APPLIED

    # 1-Click Sovereign Rollback
    rb_success, rb_msg = engine.rollback(proposal.proposal_id, actor="shoeb_ahmad")
    assert rb_success is True
    assert target.read_text(encoding="utf-8") == original_code
    assert hashlib.sha256(target.read_bytes()).hexdigest() == proposal.original_sha256
