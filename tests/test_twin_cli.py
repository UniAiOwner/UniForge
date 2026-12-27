"""CLI tests for `uniforge twin` subapp (`scan`, `status`, `stale`)."""

from __future__ import annotations

import json
from pathlib import Path
from typer.testing import CliRunner

from unimemory.digital_twin.models import FreshnessState, ProjectDigitalTwin
from unimemory.digital_twin.scanner import DigitalTwinScanner
from unimemory.objectgraph.compiler import compile_markdown_file
from uniforge.cli import app


def test_twin_help() -> None:
    runner = CliRunner()
    res = runner.invoke(app, ["twin", "--help"])
    assert res.exit_code == 0, res.output
    assert "scan" in res.output
    assert "status" in res.output
    assert "stale" in res.output


def test_twin_scan_status_and_incremental_persist(tmp_path: Path) -> None:
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "main.py").write_text("print('ok')\n", encoding="utf-8")

    runner = CliRunner()

    # First scan with --no-persist should not write .unigov/digital_twin.json
    res_nopersist = runner.invoke(app, ["twin", "scan", "--repo", str(tmp_path), "--no-persist"])
    assert res_nopersist.exit_code == 0, res_nopersist.output
    assert not (tmp_path / ".unigov" / "digital_twin.json").exists()

    # Persisted JSON scan #1
    res_scan1 = runner.invoke(app, ["twin", "scan", "--repo", str(tmp_path), "--json"])
    assert res_scan1.exit_code == 0, res_scan1.output
    data1 = json.loads(res_scan1.stdout)
    assert data1["freshness"] == "CURRENT_RECONCILED"
    assert data1["scan_count"] == 1
    assert (tmp_path / ".unigov" / "digital_twin.json").is_file()

    # Persisted JSON scan #2 increments scan_count
    res_scan2 = runner.invoke(app, ["twin", "scan", "--repo", str(tmp_path), "--json"])
    assert res_scan2.exit_code == 0, res_scan2.output
    data2 = json.loads(res_scan2.stdout)
    assert data2["scan_count"] == 2
    assert data2["last_delta"]["unchanged_files"] == ["src/main.py"]

    # Status reads cached snapshot
    res_status = runner.invoke(app, ["twin", "status", "--repo", str(tmp_path), "--json"])
    assert res_status.exit_code == 0, res_status.output
    status_data = json.loads(res_status.stdout)
    assert status_data["is_verified"] is True
    assert status_data["from_cache"] is True
    assert status_data["file_count"] == 1


def test_twin_stale_detects_outdated_og_and_strict_exits_nonzero(tmp_path: Path) -> None:
    md_path = tmp_path / "arch.md"
    md_path.write_text("# Architecture\n\n## Core\n\nInitial text.\n", encoding="utf-8")
    og_path = tmp_path / "arch.og"
    compile_markdown_file(md_path, output_og_path=og_path, write_file=True)

    runner = CliRunner()

    # Clean state: stale --strict exits 0
    res_clean = runner.invoke(app, ["twin", "stale", "--repo", str(tmp_path), "--strict", "--json"])
    assert res_clean.exit_code == 0, res_clean.output
    clean_data = json.loads(res_clean.stdout)
    assert clean_data["is_verified"] is True
    assert clean_data["stale_count"] == 0
    assert clean_data["incompatible_og_count"] == 0

    # Modify canonical .md without recompiling .og -> stale
    md_path.write_text("# Architecture\n\n## Core\n\nModified text.\n", encoding="utf-8")

    res_stale = runner.invoke(app, ["twin", "stale", "--repo", str(tmp_path), "--json"])
    assert res_stale.exit_code == 0, res_stale.output
    stale_data = json.loads(res_stale.stdout)
    assert stale_data["is_verified"] is False
    assert stale_data["freshness"] == "STALE"
    assert stale_data["incompatible_og_count"] == 1
    assert stale_data["incompatible_og"][0]["og_path"] == "arch.og"

    # --strict exits with 1 when stale artifacts exist
    res_strict = runner.invoke(app, ["twin", "stale", "--repo", str(tmp_path), "--strict"])
    assert res_strict.exit_code == 1


def test_twin_cli_matches_digital_twin_scanner_digest(tmp_path: Path) -> None:
    (tmp_path / "mod.py").write_text("VALUE = 42\n", encoding="utf-8")
    direct_twin = DigitalTwinScanner(tmp_path, project_id="parity").scan()
    assert isinstance(direct_twin, ProjectDigitalTwin)
    assert direct_twin.freshness == FreshnessState.CURRENT_RECONCILED

    runner = CliRunner()
    res = runner.invoke(
        app,
        ["twin", "scan", "--repo", str(tmp_path), "--project-id", "parity", "--no-persist", "--json"],
    )
    assert res.exit_code == 0, res.output
    cli_twin = ProjectDigitalTwin.model_validate_json(res.stdout)
    assert cli_twin.snapshot_digest() == direct_twin.snapshot_digest()
