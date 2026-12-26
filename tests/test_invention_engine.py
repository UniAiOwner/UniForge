"""Tests for UniForge Research & New Invention Engine."""

import json
from pathlib import Path
from typer.testing import CliRunner

from uniforge.cli import app
from uniforge.invention_engine import InventionEngine
from uniforge.spec_architect import SpecArchitect


def test_invention_engine_scoring_gate_and_spec_export(tmp_path: Path) -> None:
    eng = InventionEngine(tmp_path)

    # Law-000 violation must be rejected
    score, ok, reason = eng.score_proposal(novelty=0.95, feasibility=0.95, offline_safe=True, law_000_safe=False)
    assert ok is False
    assert score == 0.0
    assert "Law-000" in (reason or "")

    # Offline research & proposal synthesis
    findings = eng.research_topic("offline pos sync", offline_only=True)
    assert len(findings) >= 1

    proposals = eng.propose_inventions("Retail POS", stack="kotlin_android", findings=findings)
    assert len(proposals) >= 2
    assert all(p.accepted for p in proposals)

    spec_path = eng.export_invention_spec(proposals[0])
    assert spec_path.is_file()
    audit = SpecArchitect().audit_spec_file(spec_path, strict_sections=True)
    assert audit.passed is True


def test_invent_cli_commands(tmp_path: Path) -> None:
    runner = CliRunner()
    r1 = runner.invoke(app, ["invent", "research", "offline sqlite wal", "--repo", str(tmp_path), "--offline-only", "--json"])
    assert r1.exit_code == 0
    assert len(json.loads(r1.stdout)) >= 1

    r2 = runner.invoke(
        app,
        ["invent", "propose", "Pharmacy POS", "--repo", str(tmp_path), "--export-specs", "--json"],
    )
    assert r2.exit_code == 0
    proposals = json.loads(r2.stdout)
    assert len(proposals) >= 2
    assert any((tmp_path / "PLANNING").glob("INV-*.md"))
