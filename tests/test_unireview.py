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
