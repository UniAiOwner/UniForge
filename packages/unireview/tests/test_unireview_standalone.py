"""Standalone unit tests for Pillar #11 (`unireview`) without `uniforge` dependency."""

from __future__ import annotations

from pathlib import Path

from unireview import (
    DIMENSION_WEIGHTS,
    QualityReviewEngine,
    UniReviewEngine,
    build_remediation_plan,
    remediate_and_certify,
)


def test_unireview_engine_scores_clean_python_file(tmp_path: Path) -> None:
    src = tmp_path / "calc.py"
    src.write_text(
        '"""Arithmetic helpers."""\n\n\ndef add(a: int, b: int) -> int:\n    """Return sum."""\n    return a + b\n',
        encoding="utf-8",
    )
    engine = UniReviewEngine()
    rep = engine.review_file(src)
    assert abs(sum(DIMENSION_WEIGHTS.values()) - 1.0) < 1e-6
    assert rep.overall_score >= 8.0
    repo_rep = engine.review_repo(tmp_path)
    assert repo_rep.files_reviewed == 1


def test_remediate_and_certify_removes_law000_shortcuts(tmp_path: Path) -> None:
    src = tmp_path / "mod.py"
    src.write_text(
        '"""Mod."""\n\ndef f(x: int) -> int:  # type: ignore\n    return x\n',
        encoding="utf-8",
    )
    rep = UniReviewEngine().review_file(src)
    plan = build_remediation_plan(rep)
    assert plan.actions
    res = remediate_and_certify(src, approved=True)
    assert res.final_score >= res.initial_score
    assert "# type: ignore" not in src.read_text(encoding="utf-8")


def test_quality_review_engine_standalone_loop(tmp_path: Path) -> None:
    src_dir = tmp_path / "src"
    src_dir.mkdir()
    bad = src_dir / "app.py"
    bad.write_text(
        '"""App."""\n\ndef inc(x: int) -> int:  # type: ignore\n    """Increment x."""\n    return x + 1\n',
        encoding="utf-8",
    )
    tests_dir = tmp_path / "tests"
    tests_dir.mkdir()
    (tests_dir / "test_app.py").write_text(
        '"""App tests."""\nfrom src.app import inc\n\ndef test_inc() -> None:\n    """Verify increment."""\n    assert inc(1) == 2\n',
        encoding="utf-8",
    )
    loop = QualityReviewEngine().run_review_loop(tmp_path, target_score=9.5, max_iterations=4)
    assert loop.achieved is True
    assert loop.final_score >= 9.5
    assert "# type: ignore" not in bad.read_text(encoding="utf-8")
