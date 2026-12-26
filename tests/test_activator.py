"""Unit tests for UniForge Project Activator."""

from __future__ import annotations

from pathlib import Path

from uniforge.activator import activate_project, introspect_project_metadata


def test_introspect_project_metadata_detects_python_and_malformed_pkg(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text('[project]\nname = "demo-app"\n', encoding="utf-8")
    (tmp_path / "package.json").write_text("{bad json", encoding="utf-8")
    (tmp_path / "README.md").write_text("# Demo\n\nRetail POS billing & ledger system.\n", encoding="utf-8")

    meta = introspect_project_metadata(tmp_path)
    assert meta["project_name"] == tmp_path.name
    assert "Python" in meta["stack"]
    assert "Retail POS billing" in meta["objective"]
    assert any("ACC-001" in c for c in meta["constraints"])


def test_activate_project_initializes_isolated_workspace(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text('[project]\nname = "sample"\n', encoding="utf-8")
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "main.py").write_text('"""Entrypoint."""\n', encoding="utf-8")

    res = activate_project(tmp_path)
    assert res["project_name"] == tmp_path.name
    assert res["gov_status"] == "INITIALIZED"
    assert (tmp_path / ".unigov" / "state.db").exists()
    assert res["task_count"] >= 1
