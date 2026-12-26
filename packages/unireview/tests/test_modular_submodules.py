"""Contract tests for modularized UniReview submodules."""

from __future__ import annotations

from unireview.ast_auditors import (
    collect_shortcut_findings,
    extract_boundary_axioms,
    inspect_kotlin_source,
    inspect_python_ast,
    inspect_systems_or_proof_source,
    max_nesting_depth,
)
from unireview.models import (
    DIMENSION_WEIGHTS,
    IGNORE_DIRS,
    SUPPORTED_EXTENSIONS,
    PackageUQI,
    UniReviewFileReport,
    UniReviewFinding,
    UniReviewRepoReport,
    clamp_score,
)


def test_unireview_models_contract() -> None:
    assert abs(sum(DIMENSION_WEIGHTS.values()) - 1.0) < 1e-9
    assert ".py" in SUPPORTED_EXTENSIONS
    assert ".git" in IGNORE_DIRS
    assert clamp_score(12.5) == 10.0
    assert clamp_score(-1.0) == 1.0
    finding = UniReviewFinding(
        rule_id="UR-TEST-001",
        dimension="correctness_logic",
        severity="LOW",
        file_path="a.py",
        message="ok",
    )
    rep = UniReviewFileReport(
        file_path="a.py",
        language="python",
        overall_score=9.0,
        dimension_scores={k: 9.0 for k in DIMENSION_WEIGHTS},
        findings=[finding],
    )
    pkg = PackageUQI(
        package_name="pkg",
        files_count=1,
        uqi_score=9.0,
        min_file_score=9.0,
        max_file_score=9.0,
    )
    repo = UniReviewRepoReport(
        repo_root="/tmp/repo",
        repository_uqi=9.0,
        files_reviewed=1,
        has_tests=True,
        package_uqi=[pkg],
        file_reports=[rep],
    )
    assert repo.files_reviewed == 1


def test_unireview_ast_auditors_contract() -> None:
    deductions, findings, hints, parse_ok = inspect_python_ast(
        '"""Doc."""\n\ndef add(a: int, b: int) -> int:\n    """Add two integers."""\n    return a + b\n',
        "mod.py",
    )
    assert parse_ok is True
    assert deductions == {}
    assert findings == []
    assert hints == []

    axioms = extract_boundary_axioms("run.py", "subprocess.run(['echo'])")
    assert len(axioms) == 1
    assert axioms[0]["kind"] == "SUBPROCESS_EXEC"

    kt_deductions, kt_findings, _ = inspect_kotlin_source("val price: Double = 10.0", "Billing.kt")
    assert kt_deductions["correctness_logic"] > 0
    assert any(f.rule_id == "LAW-ACC-001" for f in kt_findings)

    sys_deductions, sys_findings, _ = inspect_systems_or_proof_source("fn f() { x.unwrap(); }", ".rs", "lib.rs")
    assert sys_deductions["reliability_error_handling"] > 0
    assert any(f.rule_id == "SYS-UNWRAP-001" for f in sys_findings)

    dims = {k: 10.0 for k in DIMENSION_WEIGHTS}
    shortcut_findings: list[UniReviewFinding] = []
    assert collect_shortcut_findings("# type" + ": ignore\n", ".py", "a.py", dims, shortcut_findings) is True
    assert max_nesting_depth(__import__("ast").parse("def f():\n    if True:\n        pass\n")) == 1
