"""Tests for UniForge SpecArchitect (Principal Doc Designer Persona)."""

import json
from pathlib import Path
from typer.testing import CliRunner
from uniforge.cli import app
from uniforge.spec_architect import SpecArchitect


def test_spec_architect_rejects_shallow_and_accepts_deep_spec(tmp_path: Path):
    architect = SpecArchitect()

    shallow = tmp_path / "shallow.md"
    shallow.write_text("# Vision\n- Fast app\n- TODO: finish later\n", encoding="utf-8")
    res_shallow = architect.audit_spec_file(shallow, min_bytes=2048)
    assert res_shallow.passed is False
    assert res_shallow.has_placeholders is True
    assert len(res_shallow.gaps) >= 3

    deep = tmp_path / "deep_spec.md"
    body = (
        "# 15. Technical Architecture\n\n"
        "## Context & User Psychology\nDetailed context explaining offline reliability.\n\n"
        "## Exact Contracts\n```kotlin\ndata class Tx(val amountPaisa: Long)\n```\n\n"
        "| Edge Case | Recovery |\n|---|---|\n| Offline | Retry via WorkManager |\n\n"
        "## Acceptance Criteria\n- Unit test asserts 1999L paise.\n\n"
    ) + ("Detailed architectural contract notes and invariant verification. " * 60)
    deep.write_text(body, encoding="utf-8")
    res_deep = architect.audit_spec_file(deep, min_bytes=2048)
    assert res_deep.passed is True
    assert len(res_deep.gaps) == 0


def test_spec_cli_audit_json(tmp_path: Path):
    plan_dir = tmp_path / "Project Plan"
    plan_dir.mkdir()
    (plan_dir / "01_vision.md").write_text("# Tiny\nToo short.\n", encoding="utf-8")

    res = CliRunner().invoke(app, ["spec", "audit", str(plan_dir), "--min-kb", "2", "--json"])
    assert res.exit_code == 1
    data = json.loads(res.stdout)
    assert data["passed"] is False
    assert data["failed_docs"] == 1
