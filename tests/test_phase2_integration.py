"""End-to-end integration tests for UniForge 2.0 Phase 2: recovery, Antigravity handoff, and Triad wiring."""

from __future__ import annotations

import json
import sqlite3
import subprocess
from pathlib import Path

from typer.testing import CliRunner
from unigov.db import init_schema
from unigov.executor import create_git_checkpoint

from uniforge.cli import app
from uniforge.review_engine import QualityReviewEngine
from uniforge.task_engine import TaskEngine


def _init_git_repo_with_task(tmp_path: Path) -> tuple[Path, sqlite3.Connection]:
    subprocess.run(["git", "init"], cwd=tmp_path, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.email", "ci@uniforge.local"], cwd=tmp_path, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.name", "UniForge CI"], cwd=tmp_path, check=True, capture_output=True)

    target = tmp_path / "calculator.py"
    target.write_text("def add(a: int, b: int) -> int:\n    return a + b\n", encoding="utf-8")
    subprocess.run(["git", "add", "calculator.py"], cwd=tmp_path, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-m", "chore: initial"], cwd=tmp_path, check=True, capture_output=True)

    gov_dir = tmp_path / ".unigov"
    gov_dir.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(gov_dir / "state.db")
    conn.row_factory = sqlite3.Row
    init_schema(conn)
    conn.execute(
        "INSERT INTO tasks (task_id, level, layer, title, description, target_files_json, verify_cmd, status) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            "T-E2E-1",
            "TASK",
            "LAYER_1_DOMAIN",
            "Implement safe calculator module",
            "Add pure integer arithmetic with zero shortcuts",
            json.dumps(["calculator.py"]),
            "python -c 'import calculator; assert calculator.add(2, 3) == 5'",
            "READY",
        ),
    )
    conn.commit()
    return target, conn


def test_governed_e2e_handoff_triad_and_bounded_recovery(tmp_path: Path) -> None:
    target, conn = _init_git_repo_with_task(tmp_path)
    try:
        engine = TaskEngine(tmp_path)

        # 1. Antigravity governed handoff packet (uniting UniGov, UniSkill, UniMemory, Deliberation, UniExec, Triad)
        packet = engine.prepare_antigravity_handoff("T-E2E-1")
        assert packet["ok"] is True
        assert packet["contract_version"] == "uniforge-antigravity-handoff-v1"
        assert packet["task"]["task_id"] == "T-E2E-1"
        assert packet["uniexec"]["seccomp"] == "allowlist"
        assert packet["human_approval_required"] is True
        assert set(packet["verification_gates"]) == {"univerify", "triad", "uniwatch"}

        # 2. Pre-execution checkpoint + simulated failure + non-interactive rollback recovery
        tag = create_git_checkpoint(conn, "T-E2E-1", repo_root=tmp_path)
        assert tag.startswith("ag-chk-T-E2E-1-")
        target.write_text("BROKEN SYNTAX (\n", encoding="utf-8")

        rec1 = engine.recover_task("T-E2E-1", reason="Syntax regression", max_retries=1)
        assert rec1["rolled_back"] is True
        assert rec1["status"] == "READY"
        assert "def add(a: int, b: int)" in target.read_text(encoding="utf-8")

        # Exhaust retry budget -> dead-letter FAILED
        rec2 = engine.recover_task("T-E2E-1", reason="Second failure", max_retries=1)
        assert rec2["status"] == "FAILED"

        # 3. Triad audit wired through QualityReviewEngine
        triad_res = QualityReviewEngine().audit_with_triad(tmp_path, [target])
        assert triad_res["passed"] is True
        assert triad_res["files_audited"] == 1
    finally:
        conn.close()


def test_uniforge_handoff_cli_json(tmp_path: Path) -> None:
    _target, conn = _init_git_repo_with_task(tmp_path)
    conn.close()
    res = CliRunner().invoke(
        app,
        ["handoff", "--repo", str(tmp_path), "--json"],
        env={"NO_COLOR": "1", "TERM": "dumb"},
    )
    assert res.exit_code == 0, res.output
    payload = json.loads(res.stdout)
    assert payload["ok"] is True
    assert payload["task"]["task_id"] == "T-E2E-1"
