"""
Unit Tests for UniMemory CLI Commands
=====================================
"""

from typer.testing import CliRunner
from unimemory.cli import app

runner = CliRunner()


def test_cli_doctor():
    result = runner.invoke(app, ["doctor"])
    assert result.exit_code == 0
    assert "UniMemory Substrate Health" in result.stdout
    assert "HEALTHY" in result.stdout


def test_cli_store_and_recall():
    res_store = runner.invoke(app, ["store", "Z3_Solver", "proves", "Mathematical_Invariants"])
    assert res_store.exit_code == 0
    assert "Stored Fact" in res_store.stdout

    res_recall = runner.invoke(app, ["recall", "Z3_Solver"])
    assert res_recall.exit_code == 0
    assert "MEMORY RECALL FOR" in res_recall.stdout


def test_cli_episode():
    res = runner.invoke(app, ["episode", "UniTerminal", "Compile Winit App", "Always run package script after cargo build", "--status", "SUCCESS"])
    assert res.exit_code == 0
    assert "Recorded Episode" in res.stdout


def test_cli_working():
    res = runner.invoke(app, ["working", "active_project", "UniMemory", "--project", "GLOBAL"])
    assert res.exit_code == 0
    assert "Stored Working Context" in res.stdout


def test_cli_status():
    res = runner.invoke(app, ["status"])
    assert res.exit_code == 0
    assert "Active Working Context" in res.stdout



def test_project_scoped_cli_commands_use_registry_bound_engine(tmp_path, monkeypatch):
    from unimemory import cli
    from unimemory.project_intelligence.registry import ProjectRegistry

    project_root = tmp_path / "project-a"
    project_root.mkdir()
    storage = tmp_path / ".uniforge"
    registry = ProjectRegistry(storage_root=storage)
    registry.register_project("project-a", project_root)

    def reject_global_engine():
        raise AssertionError("project-scoped CLI command used the global engine")

    monkeypatch.setattr(cli, "get_engine", reject_global_engine)

    commands = [
        ["working", "scope_probe", "project-a-value", "--project", "project-a", "--storage", str(storage)],
        ["sync-knowledge", str(project_root), "--scope", "project-a", "--storage", str(storage)],
        ["project-state", "--scope", "project-a", "--storage", str(storage)],
        ["conflicts", "--scope", "project-a", "--storage", str(storage)],
        ["recall", "scope_probe", "--project", "project-a", "--storage", str(storage)],
    ]
    for command in commands:
        result = runner.invoke(app, command)
        assert result.exit_code == 0, (command, result.stdout, result.exception)

    project_engine = registry.open_project_engine("project-a")
    try:
        row = project_engine.conn.execute(
            "SELECT value_json FROM working_context WHERE key = ? AND project_scope = ?",
            ("scope_probe", "project-a"),
        ).fetchone()
        assert row is not None
        assert row["value_json"] == "project-a-value"
    finally:
        project_engine.close()


def test_project_scoped_sync_rejects_unregistered_workspace(tmp_path):
    from unimemory.project_intelligence.registry import ProjectRegistry

    storage = tmp_path / ".uniforge"
    registered_root = tmp_path / "registered"
    foreign_root = tmp_path / "foreign"
    registered_root.mkdir()
    foreign_root.mkdir()
    registry = ProjectRegistry(storage_root=storage)
    registry.register_project("project-a", registered_root)

    result = runner.invoke(
        app,
        ["sync-knowledge", str(foreign_root), "--scope", "project-a", "--storage", str(storage)],
    )
    assert result.exit_code != 0
    assert result.exception is not None
    assert "cannot operate on workspace" in str(result.exception)
