"""Tests for UniGov 2.1 UG-002: Mandatory Verification Evidence."""

from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

import pytest
import typer
from unigov.db import compute_task_revision, init_schema
from unigov.executor import verify_and_unlock


def _setup_workspace(
    tmp_path: Path,
    *,
    verify_cmd: str | None,
    with_dependent: bool = True,
) -> sqlite3.Connection:
    (tmp_path / "module.py").write_text("VALUE = 42\n", encoding="utf-8")
    (tmp_path / "dep.py").write_text("# dependent\n", encoding="utf-8")
    conn = sqlite3.connect(tmp_path / "state.db")
    conn.row_factory = sqlite3.Row
    init_schema(conn)
    with conn:
        conn.execute(
            "INSERT INTO tasks (task_id, level, title, description, target_files_json, verify_cmd, status) "
            "VALUES (?, 'TASK', 'Implement module', 'Add VALUE', ?, ?, 'READY')",
            ("T-1", json.dumps(["module.py"]), verify_cmd),
        )
        if with_dependent:
            conn.execute(
                "INSERT INTO tasks (task_id, level, title, description, target_files_json, verify_cmd, status) "
                "VALUES ('T-2', 'TASK', 'Dependent', 'Depends on T-1', ?, 'python --version', 'PENDING')",
                (json.dumps(["dep.py"]),),
            )
            conn.execute("INSERT INTO task_dependencies (task_id, depends_on_task_id) VALUES ('T-2', 'T-1')")
    return conn


def test_missing_verify_cmd_fails_closed_and_records_evidence(tmp_path: Path) -> None:
    conn = _setup_workspace(tmp_path, verify_cmd=None)
    try:
        with pytest.raises(typer.Exit) as exc:
            verify_and_unlock("T-1", conn=conn, repo_root=tmp_path)
        assert exc.value.exit_code == 1
        assert conn.execute("SELECT status FROM tasks WHERE task_id = 'T-1'").fetchone()["status"] == "FAILED"
        assert conn.execute("SELECT status FROM tasks WHERE task_id = 'T-2'").fetchone()["status"] == "PENDING"
        vr = conn.execute("SELECT status, passed FROM verification_runs WHERE task_id = 'T-1'").fetchone()
        assert vr["status"] == "MISSING_COMMAND"
        assert vr["passed"] == 0
    finally:
        conn.close()


def test_empty_verify_cmd_fails_closed(tmp_path: Path) -> None:
    conn = _setup_workspace(tmp_path, verify_cmd="   \t  ")
    try:
        with pytest.raises(typer.Exit) as exc:
            verify_and_unlock("T-1", conn=conn, repo_root=tmp_path)
        assert exc.value.exit_code == 1
        assert conn.execute("SELECT status FROM tasks WHERE task_id = 'T-1'").fetchone()["status"] == "FAILED"
        vr = conn.execute("SELECT status, passed FROM verification_runs WHERE task_id = 'T-1'").fetchone()
        assert vr["status"] == "INVALID_COMMAND"
        assert vr["passed"] == 0
    finally:
        conn.close()


def test_shell_injection_verify_cmd_rejected_without_shell_true(tmp_path: Path) -> None:
    marker = tmp_path / "pwned.txt"
    cmd = f"{sys.executable} -c \"print('ok')\" && touch {marker}"
    conn = _setup_workspace(tmp_path, verify_cmd=cmd)
    try:
        with pytest.raises(typer.Exit) as exc:
            verify_and_unlock("T-1", conn=conn, repo_root=tmp_path)
        assert exc.value.exit_code == 1
        assert not marker.exists()
        vr = conn.execute("SELECT status, passed FROM verification_runs WHERE task_id = 'T-1'").fetchone()
        assert vr["status"] == "INVALID_COMMAND"
        assert vr["passed"] == 0
    finally:
        conn.close()


def test_nonzero_exit_code_prevents_completion_and_dependent_unlock(tmp_path: Path) -> None:
    (tmp_path / "fail_check.py").write_text("import sys\nprint('boom')\nsys.exit(2)\n", encoding="utf-8")
    cmd = f"{sys.executable} fail_check.py"
    conn = _setup_workspace(tmp_path, verify_cmd=cmd)
    try:
        with pytest.raises(typer.Exit) as exc:
            verify_and_unlock("T-1", conn=conn, repo_root=tmp_path)
        assert exc.value.exit_code == 1
        assert conn.execute("SELECT status FROM tasks WHERE task_id = 'T-1'").fetchone()["status"] == "FAILED"
        assert conn.execute("SELECT status FROM tasks WHERE task_id = 'T-2'").fetchone()["status"] == "PENDING"
        vr = conn.execute("SELECT status, passed, exit_code FROM verification_runs WHERE task_id = 'T-1'").fetchone()
        assert vr["status"] == "VERIFICATION_FAILED"
        assert vr["passed"] == 0
        assert vr["exit_code"] == 2
    finally:
        conn.close()


def test_successful_verification_persists_revision_matched_evidence_and_unlocks(tmp_path: Path) -> None:
    (tmp_path / "pass_check.py").write_text("import module\nassert module.VALUE == 42\nprint('verified-ok')\n", encoding="utf-8")
    cmd = f"{sys.executable} pass_check.py"
    conn = _setup_workspace(tmp_path, verify_cmd=cmd)
    try:
        task_before = conn.execute("SELECT * FROM tasks WHERE task_id = 'T-1'").fetchone()
        expected_rev = compute_task_revision(task_before)

        verify_and_unlock("T-1", conn=conn, repo_root=tmp_path)

        assert conn.execute("SELECT status FROM tasks WHERE task_id = 'T-1'").fetchone()["status"] == "COMPLETED"
        assert conn.execute("SELECT status FROM tasks WHERE task_id = 'T-2'").fetchone()["status"] == "READY"
        vr = conn.execute("SELECT * FROM verification_runs WHERE task_id = 'T-1'").fetchone()
        assert vr["status"] == "VERIFICATION_PASSED"
        assert vr["passed"] == 1
        assert vr["exit_code"] == 0
        assert vr["task_revision"] == expected_rev
        assert vr["output_sha256"]
        assert vr["working_tree_sha256_before"] == vr["working_tree_sha256_after"]
        assert vr["started_at"] and vr["finished_at"]
    finally:
        conn.close()


def test_verifying_lifecycle_transition_observed_during_command(tmp_path: Path, monkeypatch) -> None:
    cmd = f"{sys.executable} -c \"print('ok')\""
    conn = _setup_workspace(tmp_path, verify_cmd=cmd, with_dependent=False)
    observed_statuses: list[str] = []
    from uniexec.platforms.linux import LinuxBubblewrapBackend
    orig_exec = LinuxBubblewrapBackend.execute

    def _spy_exec(self, req):
        row = conn.execute("SELECT status FROM tasks WHERE task_id = 'T-1'").fetchone()
        observed_statuses.append(row["status"])
        return orig_exec(self, req)

    try:
        monkeypatch.setattr("uniexec.platforms.linux.LinuxBubblewrapBackend.execute", _spy_exec)
        verify_and_unlock("T-1", conn=conn, repo_root=tmp_path)
        assert observed_statuses == ["VERIFYING"]
    finally:
        conn.close()


def test_task_revision_change_during_verification_marks_stale_evidence(tmp_path: Path, monkeypatch) -> None:
    cmd = f"{sys.executable} -c \"print('ok')\""
    conn = _setup_workspace(tmp_path, verify_cmd=cmd)
    from uniexec.platforms.linux import LinuxBubblewrapBackend
    orig_exec = LinuxBubblewrapBackend.execute

    def _mutate_spec_mid_run(self, req):
        res = orig_exec(self, req)
        with conn:
            conn.execute("UPDATE tasks SET description = 'Mutated spec mid-run' WHERE task_id = 'T-1'")
        return res

    try:
        monkeypatch.setattr("uniexec.platforms.linux.LinuxBubblewrapBackend.execute", _mutate_spec_mid_run)
        with pytest.raises(typer.Exit) as exc:
            verify_and_unlock("T-1", conn=conn, repo_root=tmp_path)
        assert exc.value.exit_code == 1
        assert conn.execute("SELECT status FROM tasks WHERE task_id = 'T-1'").fetchone()["status"] == "FAILED"
        assert conn.execute("SELECT status FROM tasks WHERE task_id = 'T-2'").fetchone()["status"] == "PENDING"
        vr = conn.execute("SELECT status, passed FROM verification_runs WHERE task_id = 'T-1'").fetchone()
        assert vr["status"] == "STALE_EVIDENCE"
        assert vr["passed"] == 0
    finally:
        conn.close()


def test_source_state_mutation_during_verification_rejects_completion(tmp_path: Path, monkeypatch) -> None:
    cmd = f"{sys.executable} -c \"print('ok')\""
    conn = _setup_workspace(tmp_path, verify_cmd=cmd)
    from uniexec.platforms.linux import LinuxBubblewrapBackend
    orig_exec = LinuxBubblewrapBackend.execute

    def _mutate_source_mid_run(self, req):
        res = orig_exec(self, req)
        (tmp_path / "module.py").write_text("VALUE = 999\n", encoding="utf-8")
        return res

    monkeypatch.setattr("uniexec.platforms.linux.LinuxBubblewrapBackend.execute", _mutate_source_mid_run)
    try:
        with pytest.raises(typer.Exit) as exc:
            verify_and_unlock("T-1", conn=conn, repo_root=tmp_path)
        assert exc.value.exit_code == 1
        assert conn.execute("SELECT status FROM tasks WHERE task_id = 'T-1'").fetchone()["status"] == "FAILED"
        assert conn.execute("SELECT status FROM tasks WHERE task_id = 'T-2'").fetchone()["status"] == "PENDING"
        vr = conn.execute("SELECT status, working_tree_sha256_before, working_tree_sha256_after FROM verification_runs WHERE task_id = 'T-1'").fetchone()
        assert vr["status"] == "VERIFICATION_FAILED"
        assert vr["working_tree_sha256_before"] != vr["working_tree_sha256_after"]
    finally:
        conn.close()


def test_evidence_persistence_failure_prevents_completed_and_unlock(tmp_path: Path) -> None:
    cmd = f"{sys.executable} -c \"print('ok')\""
    conn = _setup_workspace(tmp_path, verify_cmd=cmd)
    try:
        # Install a trigger that aborts updating verification_runs to VERIFICATION_PASSED
        conn.execute(
            """
            CREATE TRIGGER abort_vr_pass BEFORE UPDATE ON verification_runs
            WHEN NEW.status = 'VERIFICATION_PASSED'
            BEGIN
                SELECT RAISE(ABORT, 'simulated persistence failure');
            END;
            """
        )
        with pytest.raises(sqlite3.DatabaseError, match="simulated persistence failure"):
            verify_and_unlock("T-1", conn=conn, repo_root=tmp_path)
        assert conn.execute("SELECT status FROM tasks WHERE task_id = 'T-1'").fetchone()["status"] != "COMPLETED"
        assert conn.execute("SELECT status FROM tasks WHERE task_id = 'T-2'").fetchone()["status"] == "PENDING"
    finally:
        conn.close()


def test_existing_db_migration_adds_verification_runs_idempotently(tmp_path: Path) -> None:
    db_path = tmp_path / "legacy.db"
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.executescript(
        """
        CREATE TABLE tasks (
            task_id TEXT PRIMARY KEY,
            parent_id TEXT,
            level TEXT NOT NULL,
            title TEXT NOT NULL,
            description TEXT NOT NULL,
            target_files_json TEXT,
            verify_cmd TEXT,
            status TEXT NOT NULL DEFAULT 'PENDING',
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            completed_at DATETIME
        );
        INSERT INTO tasks (task_id, level, title, description, status)
        VALUES ('OLD-1', 'TASK', 'Legacy task', 'Pre-migration', 'READY');
        """
    )
    init_schema(conn)
    init_schema(conn)
    try:
        tbl = conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='verification_runs'").fetchone()
        assert tbl is not None
        row = conn.execute("SELECT task_id, status FROM tasks WHERE task_id = 'OLD-1'").fetchone()
        assert row["status"] == "READY"
    finally:
        conn.close()


def test_nontarget_modified_helper_content_change_with_same_git_status_rejected(tmp_path: Path, monkeypatch) -> None:
    import subprocess as _sp
    from uniexec.platforms.linux import LinuxBubblewrapBackend

    _sp.run(["git", "init"], cwd=tmp_path, check=True, capture_output=True)
    _sp.run(["git", "config", "user.email", "ci@uniforge.local"], cwd=tmp_path, check=True, capture_output=True)
    _sp.run(["git", "config", "user.name", "UniForge CI"], cwd=tmp_path, check=True, capture_output=True)

    (tmp_path / "helper.py").write_text("FACTOR = 1\n", encoding="utf-8")
    (tmp_path / "module.py").write_text("VALUE = 42\n", encoding="utf-8")
    _sp.run(["git", "add", "helper.py", "module.py"], cwd=tmp_path, check=True, capture_output=True)
    _sp.run(["git", "commit", "-m", "init"], cwd=tmp_path, check=True, capture_output=True)

    # Pre-modify non-target helper.py so its git status is ` M helper.py` BEFORE verification
    (tmp_path / "helper.py").write_text("FACTOR = 2\n", encoding="utf-8")

    conn = _setup_workspace(tmp_path, verify_cmd=f"{sys.executable} -c \"print('ok')\"")
    status_before = _sp.run(["git", "status", "--porcelain"], cwd=tmp_path, capture_output=True, text=True).stdout
    orig_exec = LinuxBubblewrapBackend.execute

    def _mutate_helper_mid_run(self, req):
        res = orig_exec(self, req)
        (tmp_path / "helper.py").write_text("FACTOR = 999\n", encoding="utf-8")
        return res

    monkeypatch.setattr("uniexec.platforms.linux.LinuxBubblewrapBackend.execute", _mutate_helper_mid_run)
    try:
        with pytest.raises(typer.Exit) as exc:
            verify_and_unlock("T-1", conn=conn, repo_root=tmp_path)
        assert exc.value.exit_code == 1
        status_after = _sp.run(["git", "status", "--porcelain"], cwd=tmp_path, capture_output=True, text=True).stdout
        assert status_after == status_before
        assert conn.execute("SELECT status FROM tasks WHERE task_id = 'T-1'").fetchone()["status"] == "FAILED"
        assert conn.execute("SELECT status FROM tasks WHERE task_id = 'T-2'").fetchone()["status"] == "PENDING"
        vr = conn.execute(
            "SELECT status, working_tree_sha256_before, working_tree_sha256_after FROM verification_runs WHERE task_id = 'T-1'"
        ).fetchone()
        assert vr["status"] == "VERIFICATION_FAILED"
        assert vr["working_tree_sha256_before"] != vr["working_tree_sha256_after"]
    finally:
        conn.close()
