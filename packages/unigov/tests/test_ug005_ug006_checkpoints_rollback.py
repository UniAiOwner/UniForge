"""UG-005 & UG-006 tests: task-scoped checkpoints and conflict-aware rollback."""

from __future__ import annotations

import sqlite3
import subprocess
from pathlib import Path
from unittest import mock

import pytest
from unigov.checkpoints import (
    CheckpointError,
    RollbackConflictError,
    create_task_checkpoint,
    finalize_task_checkpoint,
    rollback_task_checkpoint,
)
from unigov.db import init_schema, update_task_metadata
from unigov.path_confinement import get_root_identity


def _init_git_repo(repo: Path) -> sqlite3.Connection:
    repo.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init"], cwd=repo, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.email", "test@unigov.local"], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.name", "UniGov Test"], cwd=repo, check=True)
    (repo / "README.md").write_text("# Init\n", encoding="utf-8")
    subprocess.run(["git", "add", "README.md"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-m", "initial"], cwd=repo, check=True, capture_output=True)

    (repo / ".unigov").mkdir(exist_ok=True)
    conn = sqlite3.connect(repo / ".unigov" / "state.db")
    conn.row_factory = sqlite3.Row
    init_schema(conn)
    return conn


def test_task_scoped_checkpoint_and_rollback_preserves_unrelated_user_work(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    conn = _init_git_repo(repo)
    try:
        (repo / "src").mkdir()
        task_a_file = repo / "src" / "task_a.py"
        task_a_file.write_text("# user pre-existing edit\nval = 1\n", encoding="utf-8")

        unrelated_staged = repo / "src" / "staged_user.py"
        unrelated_staged.write_text("staged = True\n", encoding="utf-8")
        subprocess.run(["git", "add", "src/staged_user.py"], cwd=repo, check=True)

        unrelated_unstaged = repo / "README.md"
        unrelated_unstaged.write_text("# User unstaged edit\n", encoding="utf-8")

        unrelated_untracked = repo / "notes_untracked.txt"
        unrelated_untracked.write_text("keep me\n", encoding="utf-8")

        conn.execute(
            "INSERT INTO tasks (task_id, level, title, description, target_files_json, status) "
            "VALUES ('T-A', 'TASK', 'Task A', 'Modify task_a and create new_a', ?, 'IN_PROGRESS')",
            ('["src/task_a.py", "src/new_a.py"]',),
        )
        conn.commit()

        head_before = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=repo, check=True, capture_output=True, text=True
        ).stdout.strip()

        chk_id = create_task_checkpoint(
            conn, "T-A", ["src/task_a.py", "src/new_a.py"], repo
        )

        # Verify zero blanket git commit / index pollution
        head_after = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=repo, check=True, capture_output=True, text=True
        ).stdout.strip()
        assert head_before == head_after

        # Simulate Task A mutations
        task_a_file.write_text("# task A mutated\nval = 999\n", encoding="utf-8")
        new_a = repo / "src" / "new_a.py"
        new_a.write_text("created_by_a = True\n", encoding="utf-8")
        finalize_task_checkpoint(conn, chk_id, repo)

        # Roll back Task A
        res = rollback_task_checkpoint(conn, "T-A", repo, checkpoint_id=chk_id)
        assert res["rolled_back"] is True
        assert res["status"] == "READY"
        assert task_a_file.read_text(encoding="utf-8") == "# user pre-existing edit\nval = 1\n"
        assert not new_a.exists()

        # Unrelated staged, unstaged, and untracked files must remain 100% intact
        assert unrelated_unstaged.read_text(encoding="utf-8") == "# User unstaged edit\n"
        assert unrelated_untracked.read_text(encoding="utf-8") == "keep me\n"
        staged_diff = subprocess.run(
            ["git", "diff", "--cached", "--name-only"],
            cwd=repo,
            check=True,
            capture_output=True,
            text=True,
        ).stdout
        assert "src/staged_user.py" in staged_diff

        # Repeated rollback must fail deterministically
        with pytest.raises(CheckpointError, match="ROLLED_BACK|No valid checkpoint"):
            rollback_task_checkpoint(conn, "T-A", repo, checkpoint_id=chk_id)
    finally:
        conn.close()


def test_rollback_conflict_detection_and_security_rejections(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "src").mkdir()
    target = repo / "src" / "app.py"
    target.write_text("v = 1\n", encoding="utf-8")

    conn = sqlite3.connect(tmp_path / "state.db")
    conn.row_factory = sqlite3.Row
    init_schema(conn)
    try:
        conn.execute(
            "INSERT INTO tasks (task_id, level, title, description, target_files_json, status) "
            "VALUES ('T-1', 'TASK', 'App', 'Desc', '[\"src/app.py\"]', 'IN_PROGRESS')"
        )
        conn.commit()

        # Unauthorized path rejected in checkpoint creation
        with pytest.raises(CheckpointError, match="Unauthorized checkpoint target"):
            create_task_checkpoint(conn, "T-1", ["../outside.py"], repo)

        chk_id = create_task_checkpoint(conn, "T-1", ["src/app.py"], repo)
        target.write_text("v = 2\n", encoding="utf-8")
        finalize_task_checkpoint(conn, chk_id, repo)

        # Concurrent external edit after finalize -> RollbackConflictError, no overwrite!
        target.write_text("v = 3_external\n", encoding="utf-8")
        with pytest.raises(RollbackConflictError, match="modified outside task scope"):
            rollback_task_checkpoint(conn, "T-1", repo, checkpoint_id=chk_id)
        assert target.read_text(encoding="utf-8") == "v = 3_external\n"

        # Revision mismatch rejected
        target.write_text("v = 2\n", encoding="utf-8")
        update_task_metadata(conn, "T-1", description="Changed spec")
        with pytest.raises(CheckpointError, match="Task revision mismatch"):
            rollback_task_checkpoint(conn, "T-1", repo, checkpoint_id=chk_id)
    finally:
        conn.close()


def test_interrupted_checkpoint_marked_aborted_and_identity_mismatch_rejected(tmp_path: Path) -> None:
    ws1 = tmp_path / "ws1"
    ws2 = tmp_path / "ws2"
    ws1.mkdir()
    ws2.mkdir()
    (ws1 / "a.py").write_text("a = 1\n", encoding="utf-8")
    ws_link = tmp_path / "ws_link"
    ws_link.symlink_to(ws1)

    conn = sqlite3.connect(tmp_path / "state.db")
    conn.row_factory = sqlite3.Row
    init_schema(conn)
    try:
        conn.execute(
            "INSERT INTO tasks (task_id, level, title, description, target_files_json, status) "
            "VALUES ('T-INT', 'TASK', 'Int', 'Desc', '[\"a.py\"]', 'IN_PROGRESS')"
        )
        conn.commit()

        with (
            mock.patch("unigov.checkpoints.confined_read_text", side_effect=OSError("disk glitch")),
            pytest.raises(CheckpointError, match="Interrupted checkpoint creation"),
        ):
            create_task_checkpoint(conn, "T-INT", ["a.py"], ws_link)

        row = conn.execute("SELECT status FROM task_checkpoints WHERE task_id = 'T-INT'").fetchone()
        assert row["status"] == "ABORTED"

        # Valid checkpoint then swap root identity -> rollback must abort
        chk_id = create_task_checkpoint(conn, "T-INT", ["a.py"], ws_link)
        root_id1 = get_root_identity(ws_link)
        ws_link.unlink()
        ws_link.symlink_to(ws2)
        with pytest.raises(CheckpointError, match="identity"):
            rollback_task_checkpoint(
                conn, "T-INT", ws_link, checkpoint_id=chk_id, expected_root_identity=root_id1
            )
    finally:
        conn.close()
