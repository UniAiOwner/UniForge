"""Regression tests for SEC-02 closure and RISK-02 user-namespace mitigation."""

from __future__ import annotations

from pathlib import Path

import pytest

from uniexec.models import ExecutionRequest
from uniexec.platforms.linux import (
    LinuxBubblewrapBackend,
    LinuxIsolationUnavailable,
    LinuxSandboxConfig,
    verify_sandbox_trust_posture,
)


def test_zero_production_allow_unverified_for_testing_true() -> None:
    repo_root = Path(__file__).resolve().parent.parent
    offenders: list[str] = []
    for base in (repo_root / "packages", repo_root / "src"):
        for py_file in base.rglob("*.py"):
            if "tests" in py_file.parts or "test_" in py_file.name:
                continue
            text = py_file.read_text(encoding="utf-8", errors="ignore")
            if "allow_unverified_for_testing=True" in text:
                offenders.append(str(py_file.relative_to(repo_root)))
    assert offenders == [], f"Production files still set allow_unverified_for_testing=True: {offenders}"


def test_verified_local_posture_and_fail_closed_on_missing_bwrap() -> None:
    posture = verify_sandbox_trust_posture("bwrap")
    assert posture["verified"] is True
    assert posture["risk_02_status"] == "MITIGATED_USERNS_LOCAL"

    backend = LinuxBubblewrapBackend(
        LinuxSandboxConfig(
            bubblewrap_path="nonexistent-bwrap-binary-xyz",
            allow_unverified_for_testing=False,
            trust_mode="VERIFIED_LOCAL",
        )
    )
    req = ExecutionRequest(source="print(1)", actor_id="sec02-test", task_id="t1")
    with pytest.raises(LinuxIsolationUnavailable, match="TRUST_GATE_FAILED"):
        backend.execute(req)
