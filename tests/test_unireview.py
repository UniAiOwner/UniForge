"""Tests for UniReview (UR-01..UR-03) Constitution, Hard Caps, and UQI."""

from __future__ import annotations

import json
from pathlib import Path

from typer.testing import CliRunner

from uniforge.cli import app
from uniforge.unireview import DIMENSION_WEIGHTS, UniReviewEngine


def test_ur01_dimension_weights_sum_to_one() -> None:
    assert abs(sum(DIMENSION_WEIGHTS.values()) - 1.0) < 1e-9
    assert len(DIMENSION_WEIGHTS) == 10


def test_ur01_critical_security_and_law000_caps_score_at_4_0(tmp_path: Path) -> None:
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_ok.py").write_text("def test_ok() -> None:\n    assert True\n", encoding="utf-8")
    src = tmp_path / "src"
    src.mkdir()
    bad = src / "danger.py"
    bad.write_text(
        '"""Danger."""\ndef run(cmd: str) -> None:  # type: ignore\n    eval(cmd)\n',
        encoding="utf-8",
    )

    rep = UniReviewEngine().review_file(bad, repo_root=tmp_path, has_tests=True)
    assert rep.overall_score <= 4.0
    assert "CRITICAL_SECURITY_OR_LAW000_CAP_4.0" in rep.caps_triggered
    assert any(f.source == "univerify" for f in rep.findings)


def test_ur01_missing_tests_caps_score_at_8_0(tmp_path: Path) -> None:
    clean = tmp_path / "clean.py"
    clean.write_text(
        '"""Clean module."""\n\ndef add(a: int, b: int) -> int:\n    """Add two integers."""\n    return a + b\n',
        encoding="utf-8",
    )

    rep = UniReviewEngine().review_file(clean, repo_root=tmp_path, has_tests=False)
    assert rep.dimension_scores["testability_coverage"] <= 3.0
    assert rep.overall_score <= 8.0
    assert "NO_TESTS_CAP_8.0" in rep.caps_triggered
    assert rep.stop_recommended is False


def test_ur02_clean_tested_module_hits_stop_threshold_without_churn(tmp_path: Path) -> None:
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_clean.py").write_text(
        '"""Tests."""\n\ndef test_add() -> None:\n    assert True\n',
        encoding="utf-8",
    )
    src = tmp_path / "src"
    src.mkdir()
    clean = src / "math_ops.py"
    clean.write_text(
        '"""Clean math module."""\n\ndef add(a: int, b: int) -> int:\n    """Add two integers."""\n    return a + b\n',
        encoding="utf-8",
    )

    rep = UniReviewEngine().review_file(clean, repo_root=tmp_path, has_tests=True)
    assert rep.overall_score >= 9.5
    assert rep.stop_recommended is True
    assert rep.caps_triggered == []


def test_ur03_uqi_separates_file_package_and_repo_and_cli_json(tmp_path: Path) -> None:
    pkg_a = tmp_path / "pkg_a"
    pkg_b = tmp_path / "pkg_b"
    tests = tmp_path / "tests"
    pkg_a.mkdir()
    pkg_b.mkdir()
    tests.mkdir()

    (tests / "test_all.py").write_text('"""Tests."""\n\ndef test_x() -> None:\n    assert True\n', encoding="utf-8")
    (pkg_a / "good.py").write_text(
        '"""Good."""\n\ndef ok(x: int) -> int:\n    """Return x."""\n    return x\n',
        encoding="utf-8",
    )
    (pkg_b / "bad.py").write_text(
        "def messy(x):\n    try:\n        return x\n    except:\n        pass\n",
        encoding="utf-8",
    )

    res = CliRunner().invoke(app, ["unireview", str(tmp_path), "--json"])
    assert res.exit_code == 0, res.stdout
    data = json.loads(res.stdout)
    assert data["files_reviewed"] == 3
    assert len(data["package_uqi"]) >= 2
    assert data["repository_uqi"] < 9.5
    assert any(f["file_path"] == "pkg_a/good.py" and f["overall_score"] >= 9.5 for f in data["file_reports"])
    assert any(f["file_path"] == "pkg_b/bad.py" and f["overall_score"] < 8.5 for f in data["file_reports"])


def test_ur01_law000_ignores_python_string_literals_but_flags_real_comments(tmp_path: Path) -> None:
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_ok.py").write_text('"""Tests."""\n\ndef test_ok() -> None:\n    assert True\n', encoding="utf-8")
    src = tmp_path / "src"
    src.mkdir()

    scanner_def = src / "scanner_rules.py"
    scanner_def.write_text(
        '"""Scanner patterns."""\n\n'
        'PATTERNS = ["@Suppress(", "@SuppressLint(", "# type: ignore", "@ts-ignore", "eslint-disable"]\n\n\n'
        'def get_patterns() -> list[str]:\n'
        '    """Return scanner patterns."""\n'
        '    return PATTERNS\n',
        encoding="utf-8",
    )
    rep_clean = UniReviewEngine().review_file(scanner_def, repo_root=tmp_path, has_tests=True)
    assert not any(f.rule_id == "LAW-000" for f in rep_clean.findings)
    assert rep_clean.overall_score >= 9.5

    real_violation = src / "suppressed.py"
    real_violation.write_text(
        '"""Suppressed."""\n\ndef f(x: int) -> int:  # type: ignore\n    return x\n',
        encoding="utf-8",
    )
    rep_bad = UniReviewEngine().review_file(real_violation, repo_root=tmp_path, has_tests=True)
    assert any(f.rule_id == "LAW-000" and f.line == 3 for f in rep_bad.findings)
    assert rep_bad.overall_score <= 4.0


def test_ur01_non_monetary_score_and_regex_exec_not_flagged(tmp_path: Path) -> None:
    from univerify.analysis.orchestrator import LayeredStaticAnalyzer

    py_rep = LayeredStaticAnalyzer.analyze("total_score: float = 9.5\n", filename="score.py")
    assert not any(f.rule_id == "LAW-ACC-001-INTEGER-PAISE" for f in py_rep.findings)

    ts_rep = LayeredStaticAnalyzer.analyze("const m = /a/.exec('a');\n", filename="app.tsx")
    assert not any(f.rule_id == "UNSAFE-DYNAMIC-EXEC" for f in ts_rep.findings)


def test_unireview_compose_responsive_rules(tmp_path: Path) -> None:
    from uniforge.unireview import UniReviewEngine

    (tmp_path / "tests").mkdir()
    bad = tmp_path / "BadScreen.kt"
    bad.write_text(
        "@Composable\nfun BadScreen() {\n    Row { Text(\"Title\") }\n}\n",
        encoding="utf-8",
    )
    rep_bad = UniReviewEngine().review_file(bad, repo_root=tmp_path, has_tests=True)
    bad_ids = {f.rule_id for f in rep_bad.findings}
    assert "UR-KT-002" in bad_ids
    assert "UR-KT-003" in bad_ids
    assert "UR-KT-004" in bad_ids

    good = tmp_path / "GoodScreen.kt"
    good.write_text(
        "@Composable\nfun GoodScreen() {\n"
        "    BoxWithConstraints(Modifier.statusBarsPadding()) {\n"
        "        Row { Text(\"Title\", maxLines = 1, overflow = TextOverflow.Ellipsis, modifier = Modifier.weight(1f)) }\n"
        "    }\n}\n",
        encoding="utf-8",
    )
    rep_good = UniReviewEngine().review_file(good, repo_root=tmp_path, has_tests=True)
    good_ids = {f.rule_id for f in rep_good.findings}
    assert "UR-KT-002" not in good_ids
    assert "UR-KT-003" not in good_ids
    assert "UR-KT-004" not in good_ids



