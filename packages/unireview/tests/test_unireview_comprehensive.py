"""Comprehensive unit and integration tests for `unireview`."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from unireview import pr_actions
from unireview.diff_blast import compute_blast_radius, get_git_changed_files
from unireview.engine import DIMENSION_WEIGHTS, UniReviewEngine
from unireview.pr_actions import _run_ruff_prefilter, run_improve_action, run_review_action
from unireview.quality_review import QualityReviewEngine, ReviewIssue
from unireview.remediate import build_remediation_plan, remediate_and_certify

_TYPE_IGNORE_COMMENT = "# type:" + " ignore"
_TS_IGNORE_COMMENT = "// @" + "ts-ignore"
_ESLINT_DISABLE_COMMENT = "// eslint" + "-disable"
_AT_SUPPRESS = "@" + "Suppress("
_AT_SUPPRESS_LINT = "@" + "SuppressLint("


def _write_clean_py(path: Path, body: str = "return a + b") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        '"""Clean arithmetic module."""\n\n\n'
        "def add_nums(a: int, b: int) -> int:\n"
        '    """Add two integers."""\n'
        f"    {body}\n",
        encoding="utf-8",
    )


def _write_clean_test(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        '"""Unit tests."""\n\n\n'
        "def test_ok() -> None:\n"
        '    """Verify truth."""\n'
        "    assert True\n",
        encoding="utf-8",
    )


# ---------------------------------------------------------------------------
# UniReviewEngine: UQI scoring, multi-language scanning, severities, repo
# ---------------------------------------------------------------------------


def test_engine_dimension_weights_and_unsupported_or_empty_files(tmp_path: Path) -> None:
    assert abs(sum(DIMENSION_WEIGHTS.values()) - 1.0) < 1e-6

    engine = UniReviewEngine()
    notes = tmp_path / "README.md"
    notes.write_text("# Docs\n", encoding="utf-8")
    rep_md = engine.review_file(notes, repo_root=tmp_path)
    assert rep_md.language == "unsupported"
    assert rep_md.overall_score == 5.0
    assert rep_md.caps_triggered == ["UNSUPPORTED_LANGUAGE"]
    assert rep_md.evidence_coverage == 0.0
    assert rep_md.review_confidence == 0.2

    empty_py = tmp_path / "empty.py"
    empty_py.write_text("   \n\t\n", encoding="utf-8")
    rep_empty = engine.review_file(empty_py, repo_root=tmp_path)
    assert rep_empty.language == "py"
    assert rep_empty.overall_score == 1.0
    assert rep_empty.caps_triggered == ["EMPTY_FILE"]


def test_engine_python_ast_metrics_and_finding_severities(tmp_path: Path) -> None:
    engine = UniReviewEngine()

    # Syntax error -> CRITICAL + SYNTAX_FAILURE_CAP_4.5
    bad_syntax = tmp_path / "broken.py"
    bad_syntax.write_text("def broken(:\n    pass\n", encoding="utf-8")
    rep_syn = engine.review_file(bad_syntax, repo_root=tmp_path, has_tests=True)
    assert rep_syn.overall_score <= 4.5
    assert "SYNTAX_FAILURE_CAP_4.5" in rep_syn.caps_triggered
    assert any(f.rule_id == "UR-SYNTAX-001" and f.severity == "CRITICAL" for f in rep_syn.findings)

    # HIGH severity (bare except + NotImplementedError) -> HIGH_SEVERITY_CAP_7.5
    high_file = tmp_path / "high_issues.py"
    long_body = "\n".join(f"    x_{i} = {i}" for i in range(82))
    high_file.write_text(
        "def oversized(a):\n"
        f"{long_body}\n"
        "    if a > 0:\n"
        "        if a > 1:\n"
        "            if a > 2:\n"
        "                if a > 3:\n"
        "                    if a > 4:\n"
        "                        return a\n"
        "    try:\n"
        "        raise NotImplementedError()\n"
        "    except:\n"
        "        pass\n",
        encoding="utf-8",
    )
    rep_high = engine.review_file(high_file, repo_root=tmp_path, has_tests=True)
    rule_ids = {f.rule_id for f in rep_high.findings}
    assert {"UR-DOC-001", "UR-TYPE-001", "UR-ARCH-001", "UR-MAINT-001", "UR-REL-001", "UR-STUB-001"} <= rule_ids
    assert "HIGH_SEVERITY_CAP_7.5" in rep_high.caps_triggered
    assert rep_high.overall_score <= 7.5
    assert rep_high.stop_recommended is False

    # String literal containing suppression marker must NOT trigger LAW-000,
    # whereas an actual comment MUST trigger LAW-000 and cap at 4.0.
    safe_str = tmp_path / "safe_str.py"
    safe_str.write_text(
        '"""Safe string literal."""\n\n\n'
        "def marker() -> str:\n"
        '    """Return text."""\n'
        f'    return "{_TYPE_IGNORE_COMMENT}"\n',
        encoding="utf-8",
    )
    rep_safe_str = engine.review_file(safe_str, repo_root=tmp_path, has_tests=True)
    assert not any(f.rule_id == "LAW-000" for f in rep_safe_str.findings)

    dirty_comment = tmp_path / "dirty_comment.py"
    dirty_comment.write_text(
        '"""Dirty comment."""\n\n\n'
        f"def bad(x: int) -> int:  {_TYPE_IGNORE_COMMENT}\n"
        '    """Return x."""\n'
        "    return x\n",
        encoding="utf-8",
    )
    rep_law = engine.review_file(dirty_comment, repo_root=tmp_path, has_tests=True)
    assert any(f.rule_id == "LAW-000" and f.severity == "CRITICAL" for f in rep_law.findings)
    assert "CRITICAL_SECURITY_OR_LAW000_CAP_4.0" in rep_law.caps_triggered
    assert rep_law.overall_score <= 4.0


def test_engine_multi_language_kotlin_and_js_ts(tmp_path: Path) -> None:
    engine = UniReviewEngine()

    kt_screen = tmp_path / "ui" / "CheckoutScreen.kt"
    kt_screen.parent.mkdir(parents=True)
    kt_screen.write_text(
        "package app.ui\n"
        "val totalAmount: Double = 99.5\n"
        "val bg = Color(0xFF112233)\n"
        "@Composable\n"
        "fun CheckoutScreen(activeSession: String, activeStoreId: String) {\n"
        "    LaunchedEffect(activeSession) { startLive(activeStoreId) }\n"
        "    val a = x!!\n"
        "    val b = y!!\n"
        "    val c = z!!\n"
        "    val d = w!!\n"
        '    Row { Text("Hello") }\n'
        "}\n",
        encoding="utf-8",
    )
    rep_kt = engine.review_file(kt_screen, repo_root=tmp_path, has_tests=True)
    kt_rules = {f.rule_id for f in rep_kt.findings}
    assert {"LAW-ACC-001", "UR-COMPOSE-001", "UR-SYNC-001", "UR-KT-001", "UR-KT-002", "UR-KT-003", "UR-KT-004"} <= kt_rules

    # Theme file should NOT trigger UR-COMPOSE-001 for Color(0x...)
    kt_theme = tmp_path / "ui" / "Theme.kt"
    kt_theme.write_text("package app.ui\nval Primary = Color(0xFF112233)\n", encoding="utf-8")
    rep_theme = engine.review_file(kt_theme, repo_root=tmp_path, has_tests=True)
    assert not any(f.rule_id == "UR-COMPOSE-001" for f in rep_theme.findings)

    ts_file = tmp_path / "web" / "index.ts"
    ts_file.parent.mkdir(parents=True)
    ts_file.write_text(f"{_TS_IGNORE_COMMENT}\nexport const x: number = 1;\n", encoding="utf-8")
    rep_ts = engine.review_file(ts_file, repo_root=tmp_path, has_tests=True)
    assert any(f.rule_id == "LAW-000" for f in rep_ts.findings)
    assert rep_ts.overall_score <= 4.0

    js_file = tmp_path / "web" / "app.js"
    js_file.write_text(f"{_ESLINT_DISABLE_COMMENT}\nexport function ok() {{ return 1; }}\n", encoding="utf-8")
    rep_js = engine.review_file(js_file, repo_root=tmp_path, has_tests=True)
    assert any(f.rule_id == "LAW-000" for f in rep_js.findings)


def test_engine_repo_uqi_clean_vs_dirty_and_empty(tmp_path: Path) -> None:
    engine = UniReviewEngine()

    empty_dir = tmp_path / "empty_repo"
    empty_dir.mkdir()
    empty_rep = engine.review_repo(empty_dir)
    assert empty_rep.files_reviewed == 0
    assert empty_rep.repository_uqi == 1.0

    # Clean repo with tests and nested packages + ignored dirs
    clean_repo = tmp_path / "clean_repo"
    _write_clean_py(clean_repo / "top.py")
    _write_clean_py(clean_repo / "pkg_a" / "mod_a.py")
    _write_clean_py(clean_repo / "pkg_b" / "sub" / "mod_b.py")
    _write_clean_test(clean_repo / "tests" / "test_clean.py")
    ignored = clean_repo / "node_modules" / "bad.js"
    ignored.parent.mkdir(parents=True)
    ignored.write_text(f"{_ESLINT_DISABLE_COMMENT}\n", encoding="utf-8")

    clean_rep = engine.review_repo(clean_repo)
    assert clean_rep.has_tests is True
    assert clean_rep.files_reviewed == 4
    assert clean_rep.repository_uqi >= 9.5
    assert clean_rep.stop_recommended is True
    pkg_names = {p.package_name for p in clean_rep.package_uqi}
    assert {"(root)", "pkg_a", "pkg_b/sub", "tests"} <= pkg_names

    # Repo without tests is capped at 8.0
    no_test_repo = tmp_path / "no_test_repo"
    _write_clean_py(no_test_repo / "mod.py")
    no_test_rep = engine.review_repo(no_test_repo)
    assert no_test_rep.has_tests is False
    assert no_test_rep.repository_uqi <= 8.0
    assert no_test_rep.stop_recommended is False

    # Dirty repo with critical finding
    dirty_repo = tmp_path / "dirty_repo"
    _write_clean_test(dirty_repo / "tests" / "test_ok.py")
    (dirty_repo / "src").mkdir()
    (dirty_repo / "src" / "bad.py").write_text(
        f"def f(x: int) -> int:  {_TYPE_IGNORE_COMMENT}\n    return x\n",
        encoding="utf-8",
    )
    dirty_rep = engine.review_repo(dirty_repo)
    assert dirty_rep.stop_recommended is False
    assert dirty_rep.repository_uqi < 9.0
    src_pkg = next(p for p in dirty_rep.package_uqi if p.package_name == "src")
    assert src_pkg.critical_findings >= 1


# ---------------------------------------------------------------------------
# pr_actions.py & diff_blast.py
# ---------------------------------------------------------------------------


def test_compute_blast_radius_transitive_and_git_changed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / "base.py").write_text(
        "def _private():\n    return 0\n"
        "def public_fn(x: int) -> int:\n    return getattr(x, 'real', 1)\n",
        encoding="utf-8",
    )
    (tmp_path / "mid.py").write_text(
        "import base\ndef mid_fn() -> int:\n    return base.public_fn(1)\n",
        encoding="utf-8",
    )
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_mid.py").write_text(
        "from mid import mid_fn\ndef test_mid() -> None:\n    assert mid_fn() == 1\n",
        encoding="utf-8",
    )
    (tmp_path / "bad_syntax.py").write_text("def broken(:\n", encoding="utf-8")

    blast = compute_blast_radius(tmp_path, changed_files=["base.py"])
    assert "public_fn" in blast.modified_symbols
    assert "_private" not in blast.modified_symbols
    assert "mid.py" in blast.affected_dependents
    assert "tests/test_mid.py" in blast.affected_dependents
    assert "tests/test_mid.py" in blast.affected_tests
    assert blast.scoped_files == ["base.py", "mid.py", "tests/test_mid.py"]
    assert any(w.pattern == "getattr" for w in blast.unsoundness_warnings)

    # Test get_git_changed_files with mocked subprocess output
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *a, **kw: SimpleNamespace(returncode=0, stdout=" M base.py\nR  old.py -> mid.py\n"),
    )
    assert get_git_changed_files(tmp_path) == ["base.py", "mid.py"]


def test_run_ruff_prefilter_clean_dirty_and_missing_binary(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    clean = tmp_path / "clean.py"
    _write_clean_py(clean)
    assert _run_ruff_prefilter(tmp_path, ["clean.py", "missing.py", "note.txt"]) == []

    bad = tmp_path / "undef.py"
    bad.write_text("def f():\n    return undefined_var\n", encoding="utf-8")
    findings = _run_ruff_prefilter(tmp_path, ["undef.py"])
    assert len(findings) >= 1
    assert findings[0].tool == "ruff"
    assert findings[0].severity == "CRITICAL"

    monkeypatch.setattr(shutil, "which", lambda _name: None)
    assert _run_ruff_prefilter(tmp_path, ["undef.py"]) == []


def test_run_review_action_councils_and_fail_closed_sandbox(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _write_clean_py(tmp_path / "clean.py")

    # Councils integration with clean file (sandbox disabled)
    res_clean = run_review_action(tmp_path, changed_files=["clean.py"], run_sandbox_proof=False)
    assert res_clean.passed is True
    assert res_clean.sandbox_test_proof.executed is False
    if pr_actions.COUNCILS_AVAILABLE:
        assert res_clean.councils_certificate is not None
        assert res_clean.councils_certificate["overall_passed"] is True

    # Councils integration with eval() -> CRITICAL finding
    (tmp_path / "unsafe.py").write_text("def run(s: str):\n    return eval(s)\n", encoding="utf-8")
    res_unsafe = run_review_action(tmp_path, changed_files=["unsafe.py"], run_sandbox_proof=False)
    assert res_unsafe.passed is False
    assert any(f.tool == "councils" and f.severity == "CRITICAL" for f in res_unsafe.deterministic_findings)

    # Fail-closed when UNIEXEC_AVAILABLE is False
    monkeypatch.setattr(pr_actions, "UNIEXEC_AVAILABLE", False)
    res_no_sandbox = run_review_action(tmp_path, changed_files=["clean.py"], run_sandbox_proof=True)
    assert res_no_sandbox.passed is False
    assert res_no_sandbox.sandbox_test_proof.passed is False
    assert "FAIL-CLOSED" in res_no_sandbox.sandbox_test_proof.summary


def test_run_improve_action_approved_and_unapproved(tmp_path: Path) -> None:
    _write_clean_test(tmp_path / "tests" / "test_ok.py")
    target = tmp_path / "mod.py"
    target.write_text(
        f"def inc(x: int) -> int:  {_TYPE_IGNORE_COMMENT}\n"
        '    """Increment."""\n'
        "    return x + 1\n",
        encoding="utf-8",
    )

    plan_wait, cert_wait = run_improve_action(tmp_path, target, approve=False)
    assert plan_wait.requires_approval is True
    assert cert_wait.status == "AWAITING_APPROVAL"
    assert _TYPE_IGNORE_COMMENT in target.read_text(encoding="utf-8")

    plan_ok, cert_ok = run_improve_action(tmp_path, target, approve=True)
    assert any(a.auto_applicable for a in plan_ok.actions)
    assert cert_ok.status in {"CERTIFIED", "INCOMPLETE"}
    assert cert_ok.score_delta > 0
    assert _TYPE_IGNORE_COMMENT not in target.read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
# remediate.py
# ---------------------------------------------------------------------------


def test_build_remediation_plan_stop_and_dedup(tmp_path: Path) -> None:
    _write_clean_test(tmp_path / "tests" / "test_ok.py")
    clean = tmp_path / "clean.py"
    _write_clean_py(clean)
    clean_rep = UniReviewEngine().review_file(clean, repo_root=tmp_path, has_tests=True)
    assert clean_rep.stop_recommended is True
    stop_plan = build_remediation_plan(clean_rep)
    assert stop_plan.stop_recommended is True
    assert stop_plan.actions == []

    # Dirty python file: auto-applicable LAW-000 & UR-DOC-001, manual UR-REL-001
    dirty = tmp_path / "dirty.py"
    dirty.write_text(
        f"def f(x: int) -> int:  {_TYPE_IGNORE_COMMENT}\n"
        "    try:\n"
        "        return x\n"
        "    except:\n"
        "        pass\n",
        encoding="utf-8",
    )
    dirty_rep = UniReviewEngine().review_file(dirty, repo_root=tmp_path, has_tests=True)
    plan = build_remediation_plan(dirty_rep)
    assert plan.stop_recommended is False
    by_rule = {a.rule_id: a for a in plan.actions}
    assert by_rule["LAW-000"].auto_applicable is True
    assert by_rule["UR-DOC-001"].auto_applicable is True
    assert by_rule["UR-REL-001"].auto_applicable is False
    assert by_rule["UR-REL-001"].manual_review_required is True


def test_remediate_and_certify_passing_and_blocked_paths(tmp_path: Path) -> None:
    tests_dir = tmp_path / "tests"
    _write_clean_test(tests_dir / "test_pass.py")

    # 1. Passing path with passing pytest command
    mod_ok = tmp_path / "mod_ok.py"
    mod_ok.write_text(
        "def mul(a: int, b: int) -> int:\n"
        '    """Multiply."""\n'
        f"    return a * b  {_TYPE_IGNORE_COMMENT}\n",
        encoding="utf-8",
    )
    cert_ok = remediate_and_certify(
        mod_ok,
        repo_root=tmp_path,
        has_tests=True,
        approved=True,
        test_cmd="pytest tests/test_pass.py -q",
    )
    assert cert_ok.status == "CERTIFIED"
    assert cert_ok.certified is True
    assert cert_ok.tests_passed is True
    assert cert_ok.univerify_findings_remaining == 0
    assert cert_ok.score_delta > 0

    # 2. Blocked / rolled-back path when tests fail
    failing_test = tests_dir / "test_fail.py"
    failing_test.write_text("def test_fail() -> None:\n    assert False\n", encoding="utf-8")
    mod_rb = tmp_path / "mod_rb.py"
    original_content = (
        "def sub(a: int, b: int) -> int:\n"
        '    """Subtract."""\n'
        f"    return a - b  {_TYPE_IGNORE_COMMENT}\n"
    )
    mod_rb.write_text(original_content, encoding="utf-8")
    cert_rb = remediate_and_certify(
        mod_rb,
        repo_root=tmp_path,
        has_tests=True,
        approved=True,
        test_cmd="pytest tests/test_fail.py -q",
    )
    assert cert_rb.status == "ROLLED_BACK"
    assert cert_rb.certified is False
    assert cert_rb.tests_passed is False
    assert cert_rb.reverted_on_failure is True
    assert mod_rb.read_text(encoding="utf-8") == original_content

    # 3. No-op stop recommended path
    clean = tmp_path / "already_clean.py"
    _write_clean_py(clean)
    cert_noop = remediate_and_certify(clean, repo_root=tmp_path, has_tests=True, approved=True)
    assert cert_noop.status == "NO_OP_STOP_RECOMMENDED"
    assert cert_noop.certified is True
    assert cert_noop.score_delta == 0.0

    # 4. Incomplete path (non-auto-fixable NotImplementedError)
    stub = tmp_path / "stub.py"
    stub.write_text(
        '"""Stub."""\n\n\ndef todo() -> None:\n    """Pending."""\n    raise NotImplementedError()\n',
        encoding="utf-8",
    )
    cert_inc = remediate_and_certify(stub, repo_root=tmp_path, has_tests=True, approved=True)
    assert cert_inc.status == "INCOMPLETE"
    assert cert_inc.certified is False


# ---------------------------------------------------------------------------
# quality_review.py
# ---------------------------------------------------------------------------


def test_quality_review_audit_with_triad(tmp_path: Path) -> None:
    clean = tmp_path / "clean.py"
    _write_clean_py(clean)
    bad = tmp_path / "bad.py"
    bad.write_text("def danger(s: str):\n    return eval(s)\n", encoding="utf-8")

    qr = QualityReviewEngine()
    res_clean = qr.audit_with_triad(tmp_path, [clean])
    assert res_clean["passed"] is True
    assert res_clean["files_audited"] == 1

    res_mixed = qr.audit_with_triad(tmp_path, [clean, bad])
    assert res_mixed["passed"] is False
    assert res_mixed["files_audited"] == 2
    assert res_mixed["reports"][1]["passed"] is False
    assert res_mixed["reports"][1]["findings"] >= 1


def test_quality_review_scan_python_ast_and_law000_detection(tmp_path: Path) -> None:
    # _scan_python_ast: >80 line function & syntax error
    body_lines = "\n".join(f"    v_{i} = {i}" for i in range(82))
    long_code = f"def huge() -> int:\n{body_lines}\n    return 1\n"
    long_issues = QualityReviewEngine._scan_python_ast(long_code, "huge.py")
    assert len(long_issues) == 1
    assert long_issues[0].rule_id == "CLEAN-001"
    assert long_issues[0].severity == "WARNING"
    assert long_issues[0].line == 1

    short_issues = QualityReviewEngine._scan_python_ast("def small() -> int:\n    return 1\n", "small.py")
    assert short_issues == []

    syn_issues = QualityReviewEngine._scan_python_ast("def broken(:\n    pass\n", "broken.py")
    assert len(syn_issues) == 1
    assert syn_issues[0].rule_id == "SYNTAX-001"
    assert syn_issues[0].penalty == 3.0
    assert syn_issues[0].auto_fixable is False

    # Law-000 shortcuts across Python, Kotlin, JS/TS + UI wiring + stubs
    repo = tmp_path / "mixed"
    repo.mkdir()
    (repo / "a.py").write_text(
        f"def f():  {_TYPE_IGNORE_COMMENT}\n    raise NotImplementedError()\n",
        encoding="utf-8",
    )
    (repo / "Screen.kt").write_text(
        f"{_AT_SUPPRESS}'UNCHECKED_CAST')\n"
        f"{_AT_SUPPRESS_LINT}'NewApi')\n"
        "fun Screen() {\n"
        "    Button(onSaveClick = {})\n"
        "    Render(items = emptyList())\n"
        "}\n",
        encoding="utf-8",
    )
    (repo / "web.ts").write_text(
        f"{_TS_IGNORE_COMMENT}\n{_ESLINT_DISABLE_COMMENT}\n// TODO: wire\n",
        encoding="utf-8",
    )

    rep = QualityReviewEngine().review_repo(repo)
    rules = {i.rule_id for i in rep.issues}
    assert {"LAW-000", "STUB-001", "WIRE-001", "WIRE-002", "STUB-002", "TEST-001"} <= rules
    assert rep.passed is False


def test_quality_review_loop_autofix_and_injected_auditors(tmp_path: Path) -> None:
    (tmp_path / "app").mkdir()
    (tmp_path / "app" / "build.gradle.kts").write_text("// gradle\n", encoding="utf-8")
    (tmp_path / ".git").mkdir()

    stub = tmp_path / "src.py"
    stub.write_text(f"def x() -> int:  {_TYPE_IGNORE_COMMENT}\n    raise NotImplementedError()\n", encoding="utf-8")

    hardener_called = False

    def _hardener(_root: Path) -> bool:
        nonlocal hardener_called
        hardener_called = True
        return True

    qr = QualityReviewEngine(
        android_auditor=lambda _r: [
            ReviewIssue(rule_id="AND-001", penalty=0.5, file_path="app/build.gradle.kts", message="Android check")
        ],
        repo_auditor=lambda _r: [
            ReviewIssue(
                rule_id="REPO-BUILD_BLOAT",
                penalty=0.5,
                file_path=".gitignore",
                message="Build bloat",
                auto_fixable=True,
            )
        ],
        repo_hardener=_hardener,
    )

    # auto_fix=False stops on iteration 1
    no_fix = qr.run_review_loop(tmp_path, target_score=9.5, max_iterations=3, auto_fix=False)
    assert no_fix.iterations_run == 1
    assert no_fix.achieved is False

    # auto_fix=True removes LAW-000, adds smoke test, calls repo_hardener, and stops when only non-fixable remain
    fixed = qr.run_review_loop(tmp_path, target_score=9.5, max_iterations=4, auto_fix=True)
    assert hardener_called is True
    assert (tmp_path / "tests" / "test_smoke_quality.py").exists()
    assert _TYPE_IGNORE_COMMENT not in stub.read_text(encoding="utf-8")
    assert any("Removed LAW-000" in msg for msg in fixed.fixes_applied)
    assert fixed.achieved is False
