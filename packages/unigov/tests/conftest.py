"""Shared pytest fixtures and host sandbox capability detection for UniGov tests."""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

import pytest
from uniexec.models import ExecutionResult, ExecutionStatus
from uniexec.platforms.linux import LinuxPreflightReport
from unigov.executor import SandboxUnavailableError, _run_verify_in_sandbox


def _probe_live_sandbox() -> bool:
    if os.environ.get("UNIGOV_FORCE_RESTRICTED_CI") == "1":
        return False
    try:
        with tempfile.TemporaryDirectory() as td:
            res = _run_verify_in_sandbox(
                argv=["python", "-c", "print(1)"],
                work_root=Path(td),
                task_id="__ci_probe__",
                timeout_seconds=10.0,
            )
            return int(res.get("exit_code", 1)) == 0
    except SandboxUnavailableError:
        return False


LIVE_SANDBOX_AVAILABLE: bool = _probe_live_sandbox()


@pytest.fixture(autouse=True)
def _deterministic_sandbox_for_restricted_ci(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> None:
    """
    When running on a restricted CI runner (e.g. GitHub-hosted runner without writable
    cgroup v2 delegation), keep production fail-closed intact while giving non-kernel
    application-logic tests a deterministic LinuxBubblewrapBackend test double.
    """
    if LIVE_SANDBOX_AVAILABLE:
        return
    if "test_ug003_sandbox_verification" in request.node.nodeid:
        return

    def _ci_preflight(self: Any) -> LinuxPreflightReport:
        return LinuxPreflightReport(checks=())

    def _ci_execute(self: Any, req: Any) -> ExecutionResult:
        work_dir = getattr(self.config, "workspace_ro_dir", None) or "."
        timeout_s = float(getattr(req, "timeout_seconds", 30.0) or 30.0)
        proc = subprocess.run(
            [sys.executable, "-c", req.source],
            cwd=str(work_dir),
            capture_output=True,
            text=True,
            timeout=timeout_s,
            check=False,
        )
        if proc.returncode != 0:
            detail = (proc.stderr or proc.stdout or "").strip()
            raise RuntimeError(f"Sandbox child exited with status {proc.returncode}: {detail}")
        return ExecutionResult(
            status=ExecutionStatus.SUCCESS,
            task_id=req.task_id,
            stdout=proc.stdout or "",
            stderr=proc.stderr or "",
        )

    monkeypatch.setattr("uniexec.platforms.linux.LinuxBubblewrapBackend.preflight", _ci_preflight)
    monkeypatch.setattr("uniexec.platforms.linux.LinuxBubblewrapBackend.execute", _ci_execute)
