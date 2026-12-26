"""Tests for UniGov 2.1 UG-003: Sandboxed Verification Execution via UniExec."""

from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

import pytest
import typer
if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from conftest import LIVE_SANDBOX_AVAILABLE
from unigov.db import init_schema
from unigov.executor import verify_and_unlock

_SKIP_NO_LIVE_SANDBOX = pytest.mark.skipif(
    not LIVE_SANDBOX_AVAILABLE,
    reason="Host runner lacks writable cgroup v2 / bwrap delegation for live kernel sandbox tests",
)


def _setup_task(tmp_path: Path, verify_cmd: str, *, with_dep: bool = True) -> sqlite3.Connection:
    (tmp_path / "module.py").write_text("VALUE = 42\n", encoding="utf-8")
    (tmp_path / "dep.py").write_text("# dep\n", encoding="utf-8")
    conn = sqlite3.connect(tmp_path / "state.db")
    conn.row_factory = sqlite3.Row
    init_schema(conn)
    with conn:
        conn.execute(
            "INSERT INTO tasks (task_id, level, title, description, target_files_json, verify_cmd, status) "
            "VALUES ('T-SB-1', 'TASK', 'Sandbox check', 'Run inside UniExec', ?, ?, 'READY')",
            (json.dumps(["module.py"]), verify_cmd),
        )
        if with_dep:
            conn.execute(
                "INSERT INTO tasks (task_id, level, title, description, target_files_json, verify_cmd, status) "
                "VALUES ('T-SB-2', 'TASK', 'Dependent', 'Locked', ?, 'python -c \"print(1)\"', 'PENDING')",
                (json.dumps(["dep.py"]),),
            )
            conn.execute("INSERT INTO task_dependencies (task_id, depends_on_task_id) VALUES ('T-SB-2', 'T-SB-1')")
    return conn


def test_missing_bwrap_fails_closed_without_host_subprocess_fallback(tmp_path: Path, monkeypatch) -> None:
    (tmp_path / "check.py").write_text("print('ok')\n", encoding="utf-8")
    conn = _setup_task(tmp_path, "python check.py")
    monkeypatch.setattr("uniexec.platforms.linux.shutil.which", lambda _: None)

    import subprocess as _sp
    orig_run = _sp.run

    def _spy_no_host_verify(argv, *args, **kwargs):
        if isinstance(argv, list) and any("check.py" in str(a) for a in argv):
            raise AssertionError("Host subprocess fallback must never execute verify_cmd")
        return orig_run(argv, *args, **kwargs)

    monkeypatch.setattr("unigov.executor.subprocess.run", _spy_no_host_verify)
    try:
        with pytest.raises(typer.Exit) as exc:
            verify_and_unlock("T-SB-1", conn=conn, repo_root=tmp_path, use_univerify=False)
        assert exc.value.exit_code == 1
        assert conn.execute("SELECT status FROM tasks WHERE task_id = 'T-SB-1'").fetchone()["status"] == "FAILED"
        assert conn.execute("SELECT status FROM tasks WHERE task_id = 'T-SB-2'").fetchone()["status"] == "PENDING"
        vr = conn.execute("SELECT status, passed, failure_category FROM verification_runs WHERE task_id = 'T-SB-1'").fetchone()
        assert vr["status"] == "SANDBOX_UNAVAILABLE"
        assert vr["passed"] == 0
    finally:
        conn.close()


def test_missing_cgroup_fails_closed_without_host_fallback(tmp_path: Path, monkeypatch) -> None:
    (tmp_path / "check.py").write_text("print('ok')\n", encoding="utf-8")
    conn = _setup_task(tmp_path, "python check.py")
    monkeypatch.setattr("uniexec.runtime.discover_delegated_cgroup_parent", lambda: None)
    try:
        with pytest.raises(typer.Exit) as exc:
            verify_and_unlock("T-SB-1", conn=conn, repo_root=tmp_path, use_univerify=False)
        assert exc.value.exit_code == 1
        vr = conn.execute("SELECT status, passed FROM verification_runs WHERE task_id = 'T-SB-1'").fetchone()
        assert vr["status"] == "SANDBOX_UNAVAILABLE"
        assert vr["passed"] == 0
    finally:
        conn.close()


@pytest.mark.parametrize("bad_cmd", ["./gradlew testDebugUnitTest", "make test", "bash -c echo"])
def test_unsupported_external_command_rejected_fail_closed(tmp_path: Path, bad_cmd: str) -> None:
    conn = _setup_task(tmp_path, bad_cmd)
    try:
        with pytest.raises(typer.Exit) as exc:
            verify_and_unlock("T-SB-1", conn=conn, repo_root=tmp_path, use_univerify=False)
        assert exc.value.exit_code == 1
        vr = conn.execute("SELECT status, passed FROM verification_runs WHERE task_id = 'T-SB-1'").fetchone()
        assert vr["status"] == "INVALID_COMMAND"
        assert vr["passed"] == 0
    finally:
        conn.close()


@_SKIP_NO_LIVE_SANDBOX
def test_live_sandbox_valid_python_verification_and_provenance(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("UNIEXEC_HOST_SECRET", "top-secret-must-not-leak")
    (tmp_path / "verify_ok.py").write_text(
        "import os, pathlib, socket\n"
        "import module\n"
        "assert module.VALUE == 42\n"
        "assert 'UNIEXEC_HOST_SECRET' not in os.environ\n"
        "assert not os.path.exists('/etc/passwd')\n"
        "pathlib.Path('/tmp/scratch.txt').write_text('scratch-ok')\n"
        "try:\n"
        "    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)\n"
        "    s.connect(('1.1.1.1', 80))\n"
        "except OSError:\n"
        "    pass\n"
        "else:\n"
        "    raise AssertionError('network must be blocked')\n"
        "print('sandbox-verified')\n",
        encoding="utf-8",
    )
    conn = _setup_task(tmp_path, "python verify_ok.py")
    try:
        verify_and_unlock("T-SB-1", conn=conn, repo_root=tmp_path, use_univerify=False)
        assert conn.execute("SELECT status FROM tasks WHERE task_id = 'T-SB-1'").fetchone()["status"] == "COMPLETED"
        assert conn.execute("SELECT status FROM tasks WHERE task_id = 'T-SB-2'").fetchone()["status"] == "READY"
        vr = conn.execute("SELECT * FROM verification_runs WHERE task_id = 'T-SB-1'").fetchone()
        assert vr["status"] == "VERIFICATION_PASSED"
        assert vr["passed"] == 1
        assert vr["exit_code"] == 0
        assert vr["sandbox_backend"] == "LinuxBubblewrapBackend"
        assert "seccomp-allowlist" in vr["sandbox_profile"]
        assert vr["command_classification"] == "PYTHON_SCRIPT"
        assert vr["cgroup_parent"]
        assert vr["workspace_sha256"]
    finally:
        conn.close()


@_SKIP_NO_LIVE_SANDBOX
def test_live_sandbox_blocks_workspace_write(tmp_path: Path) -> None:
    (tmp_path / "write_ws.py").write_text(
        "open('module.py', 'w').write('HACKED = 1\\n')\n",
        encoding="utf-8",
    )
    conn = _setup_task(tmp_path, "python write_ws.py")
    try:
        with pytest.raises(typer.Exit) as exc:
            verify_and_unlock("T-SB-1", conn=conn, repo_root=tmp_path, use_univerify=False)
        assert exc.value.exit_code == 1
        assert (tmp_path / "module.py").read_text(encoding="utf-8") == "VALUE = 42\n"
        assert conn.execute("SELECT status FROM tasks WHERE task_id = 'T-SB-1'").fetchone()["status"] == "FAILED"
        assert conn.execute("SELECT status FROM tasks WHERE task_id = 'T-SB-2'").fetchone()["status"] == "PENDING"
        vr = conn.execute("SELECT status, passed FROM verification_runs WHERE task_id = 'T-SB-1'").fetchone()
        assert vr["status"] == "VERIFICATION_FAILED"
        assert vr["passed"] == 0
    finally:
        conn.close()


@pytest.mark.parametrize("pytest_cmd", ["pytest -q", "python -m pytest -q"])
def test_pytest_command_rejected_until_sandbox_runtime_packaged(tmp_path: Path, pytest_cmd: str) -> None:
    conn = _setup_task(tmp_path, pytest_cmd)
    try:
        with pytest.raises(typer.Exit) as exc:
            verify_and_unlock("T-SB-1", conn=conn, repo_root=tmp_path, use_univerify=False)
        assert exc.value.exit_code == 1
        vr = conn.execute("SELECT status, passed, output_snippet FROM verification_runs WHERE task_id = 'T-SB-1'").fetchone()
        assert vr["status"] == "INVALID_COMMAND"
        assert vr["passed"] == 0
        assert "UG-003-BL-PYTEST" in vr["output_snippet"]
    finally:
        conn.close()


@_SKIP_NO_LIVE_SANDBOX
def test_live_sandbox_cleans_up_child_cgroup_after_execution(tmp_path: Path) -> None:
    from uniexec.runtime import discover_delegated_cgroup_parent

    parent = discover_delegated_cgroup_parent()
    assert parent is not None
    before = {p.name for p in Path(parent).glob("uniexec-*")}

    (tmp_path / "ok.py").write_text("print('cgroup-cleanup-ok')\n", encoding="utf-8")
    conn = _setup_task(tmp_path, "python ok.py")
    try:
        verify_and_unlock("T-SB-1", conn=conn, repo_root=tmp_path, use_univerify=False)
        after = {p.name for p in Path(parent).glob("uniexec-*")}
        assert after == before
    finally:
        conn.close()


@_SKIP_NO_LIVE_SANDBOX
def test_live_sandbox_enforces_scratch_tmpfs_size_limit(tmp_path: Path) -> None:
    (tmp_path / "fill_tmp.py").write_text(
        "with open('/tmp/too_big.bin', 'wb') as f:\n"
        "    f.write(b'x' * (40 * 1024 * 1024))\n",
        encoding="utf-8",
    )
    conn = _setup_task(tmp_path, "python fill_tmp.py")
    try:
        with pytest.raises(typer.Exit) as exc:
            verify_and_unlock("T-SB-1", conn=conn, repo_root=tmp_path, use_univerify=False)
        assert exc.value.exit_code == 1
        assert conn.execute("SELECT status FROM tasks WHERE task_id = 'T-SB-1'").fetchone()["status"] == "FAILED"
        assert conn.execute("SELECT status FROM tasks WHERE task_id = 'T-SB-2'").fetchone()["status"] == "PENDING"
        vr = conn.execute("SELECT status, passed FROM verification_runs WHERE task_id = 'T-SB-1'").fetchone()
        assert vr["status"] == "VERIFICATION_FAILED"
        assert vr["passed"] == 0
    finally:
        conn.close()


@_SKIP_NO_LIVE_SANDBOX
def test_sandbox_timeout_terminates_process_and_fails_closed(tmp_path: Path, monkeypatch) -> None:
    from unigov import executor as _ex

    orig_runner = _ex._run_verify_in_sandbox
    monkeypatch.setattr(
        "unigov.executor._run_verify_in_sandbox",
        lambda *, argv, work_root, task_id, timeout_seconds=0.5: orig_runner(
            argv=argv, work_root=work_root, task_id=task_id, timeout_seconds=0.5
        ),
    )
    (tmp_path / "hang.py").write_text("import time\ntime.sleep(10)\n", encoding="utf-8")
    conn = _setup_task(tmp_path, "python hang.py")
    try:
        with pytest.raises(typer.Exit) as exc:
            verify_and_unlock("T-SB-1", conn=conn, repo_root=tmp_path, use_univerify=False)
        assert exc.value.exit_code == 1
        assert conn.execute("SELECT status FROM tasks WHERE task_id = 'T-SB-1'").fetchone()["status"] == "FAILED"
        vr = conn.execute("SELECT status, passed, failure_category FROM verification_runs WHERE task_id = 'T-SB-1'").fetchone()
        assert vr["status"] == "VERIFICATION_FAILED"
        assert vr["failure_category"] == "TIMEOUT"
        assert vr["passed"] == 0
    finally:
        conn.close()


def test_cgroup_setup_failure_fails_closed(tmp_path: Path, monkeypatch) -> None:
    from uniexec.platforms.cgroups import CgroupV2Unavailable

    def _fail_create(self):
        raise CgroupV2Unavailable("simulated cgroup setup failure")

    monkeypatch.setattr("uniexec.platforms.cgroups.CgroupV2Manager.create", _fail_create)
    (tmp_path / "ok.py").write_text("print('ok')\n", encoding="utf-8")
    conn = _setup_task(tmp_path, "python ok.py")
    try:
        with pytest.raises(typer.Exit) as exc:
            verify_and_unlock("T-SB-1", conn=conn, repo_root=tmp_path, use_univerify=False)
        assert exc.value.exit_code == 1
        assert conn.execute("SELECT status FROM tasks WHERE task_id = 'T-SB-1'").fetchone()["status"] == "FAILED"
        assert conn.execute("SELECT status FROM tasks WHERE task_id = 'T-SB-2'").fetchone()["status"] == "PENDING"
        vr = conn.execute("SELECT status, passed FROM verification_runs WHERE task_id = 'T-SB-1'").fetchone()
        assert vr["status"] == "SANDBOX_UNAVAILABLE"
        assert vr["passed"] == 0
    finally:
        conn.close()


def test_cgroup_cleanup_failure_fails_closed(tmp_path: Path, monkeypatch) -> None:
    from uniexec.platforms.cgroups import CgroupV2Lease, CgroupV2Unavailable

    orig_close = CgroupV2Lease.close

    def _fail_close(self):
        orig_close(self)
        raise CgroupV2Unavailable("simulated cgroup cleanup failure")

    monkeypatch.setattr("uniexec.platforms.cgroups.CgroupV2Lease.close", _fail_close)
    import subprocess as _sp
    orig_run = _sp.run

    def _spy_no_host(argv, *a, **kw):
        if isinstance(argv, list) and any("ok.py" in str(x) for x in argv):
            raise AssertionError("Host fallback forbidden")
        return orig_run(argv, *a, **kw)

    monkeypatch.setattr("unigov.executor.subprocess.run", _spy_no_host)
    (tmp_path / "ok.py").write_text("print('ok')\n", encoding="utf-8")
    conn = _setup_task(tmp_path, "python ok.py")
    try:
        with pytest.raises(typer.Exit) as exc:
            verify_and_unlock("T-SB-1", conn=conn, repo_root=tmp_path, use_univerify=False)
        assert exc.value.exit_code == 1
        assert conn.execute("SELECT status FROM tasks WHERE task_id = 'T-SB-1'").fetchone()["status"] == "FAILED"
        assert conn.execute("SELECT status FROM tasks WHERE task_id = 'T-SB-2'").fetchone()["status"] == "PENDING"
        vr = conn.execute(
            "SELECT status, passed, output_snippet FROM verification_runs WHERE task_id = 'T-SB-1'"
        ).fetchone()
        assert vr["status"] == "SANDBOX_UNAVAILABLE"
        assert vr["passed"] == 0
        assert "cleanup failure" in vr["output_snippet"]
        audit = conn.execute(
            "SELECT check_type, passed, output_snippet FROM audit_logs WHERE task_id = 'T-SB-1' AND check_type = 'SANDBOX_UNAVAILABLE'"
        ).fetchone()
        assert audit["passed"] == 0
        assert "cleanup failure" in audit["output_snippet"]
    finally:
        conn.close()
