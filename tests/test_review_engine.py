"""Tests for UniForge QualityReviewEngine (1-10 self-review & auto-fix loop)."""

import json
from pathlib import Path
from typer.testing import CliRunner
from uniforge.cli import app
from uniforge.review_engine import QualityReviewEngine


def test_review_loop_scores_and_auto_fixes_to_target(tmp_path: Path) -> None:
    src = tmp_path / "src"
    src.mkdir()
    bad_file = src / "calc.py"
    bad_file.write_text(
        '"""Calc."""\ndef add(a: int, b: int) -> int:  # type: ignore\n    return a + b\n',
        encoding="utf-8",
    )

    engine = QualityReviewEngine()
    initial = engine.review_repo(tmp_path, target_score=9.5)
    assert initial.score < 9.5
    assert any(i.rule_id == "LAW-000" for i in initial.issues)
    assert any(i.rule_id == "TEST-001" for i in initial.issues)

    # Real test directory present; loop must NOT generate fake smoke tests and must fix LAW-000
    tests_dir = tmp_path / "tests"
    tests_dir.mkdir()
    (tests_dir / "test_calc.py").write_text(
        '"""Calc tests."""\nfrom src.calc import add\n\ndef test_add() -> None:\n    assert add(1, 2) == 3\n',
        encoding="utf-8",
    )
    res = CliRunner().invoke(
        app,
        ["review", "--repo", str(tmp_path), "--target", "9.5", "--max-iters", "5", "--json"],
    )
    assert res.exit_code == 0
    payload = json.loads(res.stdout)
    assert payload["achieved"] is True
    assert payload["final_score"] >= 9.5
    assert "# type: ignore" not in bad_file.read_text(encoding="utf-8")
    assert not (tests_dir / "test_smoke_quality.py").exists()


def test_review_catches_empty_click_handlers_empty_list_and_bridge_stubs(tmp_path: Path) -> None:
    ui_dir = tmp_path / "app" / "src" / "main" / "java" / "com" / "app" / "presentation"
    ui_dir.mkdir(parents=True)
    (ui_dir / "Screen.kt").write_text(
        'fun Screen() { Btn(onAddClick = {}); Export(transactions = emptyList()) }\n// Bridge point for SDK\n',
        encoding="utf-8",
    )
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_ok.py").write_text("def test_ok(): assert True\n", encoding="utf-8")

    report = QualityReviewEngine().review_repo(tmp_path, target_score=9.5)
    rule_ids = {i.rule_id for i in report.issues}
    assert "WIRE-001" in rule_ids
    assert "WIRE-002" in rule_ids
    assert "STUB-002" in rule_ids
    assert report.score < 9.5
