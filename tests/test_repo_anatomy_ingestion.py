"""Tests for UniForge Repo Anatomy & Planning RAG Ingestion Engine."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from typer.testing import CliRunner

from uniforge.cli import app as uniforge_app
from uniforge.repo_anatomy import dissect_repository, ingest_repo_anatomy


def _make_sample_repo(repo_dir: Path) -> None:
    (repo_dir / "pkg").mkdir(parents=True)
    (repo_dir / "README.md").write_text("# Sample Repo\nA minimal sample repository.\n", encoding="utf-8")
    (repo_dir / "pkg" / "core.py").write_text(
        '"""Core engine."""\n\nclass Engine:\n    def run(self):\n        return 1\n\ndef helper():\n    return True\n',
        encoding="utf-8",
    )


def test_dissect_and_ingest_repo_writes_anatomy_and_syncs_rag(tmp_path: Path, monkeypatch) -> None:
    sample_repo = tmp_path / "sample_repo"
    _make_sample_repo(sample_repo)

    active_project = tmp_path / "active_project"
    (active_project / "PLANNING").mkdir(parents=True)
    existing_plan = active_project / "PLANNING" / "EXISTING_PLAN.md"
    existing_plan.write_text("# Existing Plan\nMust remain intact.\n", encoding="utf-8")

    isolated_db = tmp_path / "isolated_brain.db"
    monkeypatch.setenv("UNICORTEX_BRAIN_MEMORY_DB", str(isolated_db))

    manifest = dissect_repository(sample_repo)
    assert manifest["total_files"] == 2
    py_entry = next(f for f in manifest["files"] if f["path"] == "pkg/core.py")
    assert py_entry["classes"][0]["name"] == "Engine"
    assert py_entry["classes"][0]["methods"] == ["run"]
    assert "helper" in py_entry["functions"]

    res = ingest_repo_anatomy(str(sample_repo), project_root=active_project, sync_rag=True)
    assert res["success"]
    assert Path(res["markdown_path"]).is_file()
    assert Path(res["json_path"]).is_file()
    assert existing_plan.read_text(encoding="utf-8") == "# Existing Plan\nMust remain intact.\n"
    assert res["rag_sync"]["errors"] == 0
    assert res["rag_sync"]["discovered"] >= 2


def test_cli_ingest_repo_json_output(tmp_path: Path) -> None:
    sample_repo = tmp_path / "cli_repo"
    _make_sample_repo(sample_repo)
    active_project = tmp_path / "proj"
    active_project.mkdir()

    runner = CliRunner()
    result = runner.invoke(
        uniforge_app,
        ["ingest-repo", str(sample_repo), "--project", str(active_project), "--no-rag-sync", "--json"],
    )
    assert result.exit_code == 0, result.output
    payload = json.loads(result.output)
    assert payload["success"] is True
    assert payload["repo_name"] == "cli_repo"
    assert payload["total_files"] == 2
