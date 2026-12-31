"""Tests for PINNED milestone pause/resume checkpoints with fail-closed drift checks."""

from __future__ import annotations

import sqlite3
import subprocess
from pathlib import Path

import pytest

from unigov.checkpoints import (
    CheckpointError,
    pause_milestone_checkpoint,
    resume_milestone_checkpoint,
)
from unigov.db import init_schema


def _init_gov_conn(db_path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    init_schema(conn)
    return conn


def _init_git_repo(ws: Path) -> str:
    ws.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init"], cwd=str(ws), check=True, capture_output=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=str(ws), check=True, capture_output=True)
    subprocess.run(["git", "config", "user.name", "Test User"], cwd=str(ws), check=True, capture_output=True)
    (ws / "README.md").write_text("v1\n", encoding="utf-8")
    subprocess.run(["git", "add", "README.md"], cwd=str(ws), check=True, capture_output=True)
    subprocess.run(["git", "commit", "-m", "init"], cwd=str(ws), check=True, capture_output=True)
    return subprocess.run(["git", "rev-parse", "HEAD"], cwd=str(ws), check=True, capture_output=True, text=True).stdout.strip()


def _seed_task(conn: sqlite3.Connection, task_id: str = "T-MILESTONE-1") -> None:
    conn.execute(
        """
        INSERT INTO tasks (task_id, level, title, description, status, verify_cmd)
        VALUES (?, 'MILESTONE', 'Milestone Task', 'Test task', 'IN_PROGRESS', 'pytest -q')
        """,
        (task_id,),
    )
    conn.commit()


def test_pause_and_resume_milestone_checkpoint_pinned_happy_path(tmp_path: Path) -> None:
    ws = tmp_path / "repo"
    head = _init_git_repo(ws)
    gov_db = tmp_path / "gov.db"
    mem_db = tmp_path / "mem.db"

    conn = _init_gov_conn(gov_db)
    _seed_task(conn)

    paused = pause_milestone_checkpoint(
        conn,
        "T-MILESTONE-1",
        ws,
        milestone_id="phase-2",
        next_action="Run final verification",
        project_scope="UniForge",
        memory_db_path=mem_db,
    )
    assert paused["paused"] is True
    assert paused["memory_class"] == "PINNED"
    assert paused["git_head"] == head
    assert paused["storage"] == "unimemory"

    resumed = resume_milestone_checkpoint(
        conn,
        ws,
        milestone_id="phase-2",
        project_scope="UniForge",
        memory_db_path=mem_db,
    )
    assert resumed["resumed"] is True
    assert resumed["task_id"] == "T-MILESTONE-1"
    assert resumed["next_action"] == "Run final verification"
    assert resumed["git_head"] == head


def test_resume_milestone_checkpoint_fails_closed_on_git_head_drift(tmp_path: Path) -> None:
    ws = tmp_path / "repo"
    _init_git_repo(ws)
    gov_db = tmp_path / "gov.db"
    mem_db = tmp_path / "mem.db"

    conn = _init_gov_conn(gov_db)
    _seed_task(conn)

    pause_milestone_checkpoint(
        conn,
        "T-MILESTONE-1",
        ws,
        milestone_id="phase-2",
        next_action="Continue",
        memory_db_path=mem_db,
    )

    # Advance git HEAD
    (ws / "README.md").write_text("v2\n", encoding="utf-8")
    subprocess.run(["git", "add", "README.md"], cwd=str(ws), check=True, capture_output=True)
    subprocess.run(["git", "commit", "-m", "drift"], cwd=str(ws), check=True, capture_output=True)

    with pytest.raises(CheckpointError, match="Git HEAD drift"):
        resume_milestone_checkpoint(conn, ws, milestone_id="phase-2", memory_db_path=mem_db)


def test_resume_milestone_checkpoint_fails_closed_on_task_revision_drift(tmp_path: Path) -> None:
    ws = tmp_path / "repo"
    _init_git_repo(ws)
    gov_db = tmp_path / "gov.db"
    mem_db = tmp_path / "mem.db"

    conn = _init_gov_conn(gov_db)
    _seed_task(conn)

    pause_milestone_checkpoint(
        conn,
        "T-MILESTONE-1",
        ws,
        milestone_id="phase-2",
        next_action="Continue",
        memory_db_path=mem_db,
    )

    # Mutate task row so compute_task_revision changes
    conn.execute("UPDATE tasks SET description = 'Mutated outside checkpoint' WHERE task_id = 'T-MILESTONE-1'")
    conn.commit()

    with pytest.raises(CheckpointError, match="Task revision drift"):
        resume_milestone_checkpoint(conn, ws, milestone_id="phase-2", memory_db_path=mem_db)
