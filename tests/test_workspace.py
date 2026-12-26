"""Unit tests for UniForge Workspace Manager."""

from __future__ import annotations

from pathlib import Path

from uniforge.workspace import get_workspace_status, init_workspace


def test_workspace_init_and_status(tmp_path: Path) -> None:
    uninit = get_workspace_status(tmp_path)
    assert uninit["status"] == "UNINITIALIZED"

    res = init_workspace(
        project_path=tmp_path,
        project_name="DemoProj",
        objective="Build reliable software",
        constraints=["Law-000"],
    )
    assert res["status"] == "INITIALIZED"
    assert (tmp_path / ".unigov" / "state.db").exists()

    active = get_workspace_status(tmp_path)
    assert active["status"] == "INITIALIZED"
    assert active["project_name"] == "DemoProj"
