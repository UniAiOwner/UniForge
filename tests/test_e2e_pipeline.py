"""Cross-plan E2E integration tests: Genesis -> SpecArchitect -> TaskEngine -> UniVerify -> RepoManager."""

import json
import subprocess
from pathlib import Path
from typer.testing import CliRunner

from uniforge.cli import app
from uniforge.repo_manager import GitHubRepoManager
from uniforge.spec_architect import SpecArchitect
from uniforge.task_engine import TaskEngine
from univerify.invariants import InvariantGuard


def test_cross_plan_e2e_pipeline(tmp_path: Path) -> None:
    runner = CliRunner()

    # 1. Dry-run auto-build creates stage checkpoint without scaffolding source files
    dry_res = runner.invoke(
        app,
        ["auto-build", "Build CLI invoice tool", "--repo", str(tmp_path), "--name", "E2EApp", "--dry-run", "--json"],
    )
    assert dry_res.exit_code == 0
    dry_data = json.loads(dry_res.stdout)
    assert dry_data["dry_run"] is True
    assert dry_data["last_completed_stage"] == 4

    # 2. Full auto-build scaffolds specs + file_graph + TaskEngine DAG + stubs
    full_res = runner.invoke(
        app,
        ["auto-build", "Build CLI invoice tool", "--repo", str(tmp_path), "--name", "E2EApp", "--json"],
    )
    assert full_res.exit_code == 0
    full_data = json.loads(full_res.stdout)
    assert full_data["wiring_passed"] is True
    assert full_data["tasks_planned"] == 8  # 5 files + 3 WAVE-FINAL gates

    # 3. Verify generated files pass UniVerify Law-000 & RepoManager
    for py_file in (tmp_path / "src").rglob("*.py"):
        inv = InvariantGuard.check_code(py_file.read_text(encoding="utf-8"), filename=py_file.name)
        assert inv.passed is True

    subprocess.run(["git", "-C", str(tmp_path), "init"], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(tmp_path), "add", "-A"], check=True, capture_output=True)
    repo_rep = GitHubRepoManager(tmp_path).audit()
    assert repo_rep.passed is True

    # 4. Resume from stage 4 cleanly
    res4 = runner.invoke(
        app,
        ["auto-build", "Build CLI invoice tool", "--repo", str(tmp_path), "--name", "E2EApp", "--from-stage", "4", "--json"],
    )
    assert res4.exit_code == 0


def test_doctor_json_output() -> None:
    res = CliRunner().invoke(app, ["doctor", "--json"])
    assert res.exit_code in (0, 1)
    payload = json.loads(res.stdout)
    assert "checks" in payload
    assert payload["total"] >= 10
