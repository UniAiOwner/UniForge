"""Tests for UniReview UR-04 (Approval-Controlled Remediation) & UR-05 (Certification)."""

from __future__ import annotations

import json
from pathlib import Path

from typer.testing import CliRunner

from uniforge.cli import app
from uniforge.unireview import UniReviewEngine
from uniforge.unireview_remediate import build_remediation_plan, remediate_and_certify


def test_ur04_approval_gate_blocks_unapproved_mutation(tmp_path: Path) -> None:
    src = tmp_path / "src"
    src.mkdir()
    target = src / "mod.py"
    original = 'def add(a: int, b: int) -> int:  # type: ignore\n    return a + b\n'
    target.write_text(original, encoding="utf-8")

    cert = remediate_and_certify(target, repo_root=tmp_path, has_tests=True, approved=False)
    assert cert.status == "AWAITING_APPROVAL"
    assert cert.certified is False
    assert target.read_text(encoding="utf-8") == original


def test_ur04_ur05_approved_remediation_and_certification_pass(tmp_path: Path) -> None:
    tests = tmp_path / "tests"
    tests.mkdir()
    (tests / "test_mod.py").write_text(
        '"""Tests."""\n\nimport sys\nfrom pathlib import Path\nsys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))\nfrom mod import add\n\ndef test_add() -> None:\n    assert add(2, 3) == 5\n',
        encoding="utf-8",
    )
    src = tmp_path / "src"
    src.mkdir()
    target = src / "mod.py"
    target.write_text('def add(a: int, b: int) -> int:  # type: ignore\n    return a + b\n', encoding="utf-8")

    initial = UniReviewEngine().review_file(target, repo_root=tmp_path, has_tests=True)
    plan = build_remediation_plan(initial)
    assert any(a.rule_id == "LAW-000" and a.auto_applicable for a in plan.actions)

    cert = remediate_and_certify(
        target, repo_root=tmp_path, has_tests=True, approved=True, test_cmd="pytest -q"
    )
    assert cert.status == "CERTIFIED"
    assert cert.certified is True
    assert cert.tests_passed is True
    assert cert.final_score >= 9.5
    assert cert.score_delta > 0.0
    assert "LAW-000" not in target.read_text(encoding="utf-8")


def test_ur05_rolls_back_on_failing_test_and_cli_json(tmp_path: Path) -> None:
    tests = tmp_path / "tests"
    tests.mkdir()
    (tests / "test_fail.py").write_text("def test_fail() -> None:\n    assert False\n", encoding="utf-8")
    target = tmp_path / "broken.py"
    original = 'def ok(x: int) -> int:  # type: ignore\n    return x\n'
    target.write_text(original, encoding="utf-8")

    res = CliRunner().invoke(
        app,
        ["unireview", str(target), "--apply", "--approve", "--test-cmd", "pytest -q", "--json"],
    )
    assert res.exit_code == 0, res.stdout
    data = json.loads(res.stdout)
    assert data["status"] == "ROLLED_BACK"
    assert data["reverted_on_failure"] is True
    assert data["certified"] is False
    assert target.read_text(encoding="utf-8") == original
