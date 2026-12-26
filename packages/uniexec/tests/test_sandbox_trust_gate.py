"""Tests for Plan #3: Sandbox Production Trust Gate & RISK-02 boundary enforcement."""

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


def test_default_config_remains_fail_closed() -> None:
    cfg = LinuxSandboxConfig(cgroup_parent="/sys/fs/cgroup/uniexec_test")
    assert cfg.allow_unverified_for_testing is False
    assert cfg.trust_mode == "FAIL_CLOSED"
    backend = LinuxBubblewrapBackend(cfg)
    req = ExecutionRequest(actor_id="test-actor", task_id="test-task", source="print('hello')", timeout_seconds=2.0)
    with pytest.raises(LinuxIsolationUnavailable, match="experimental and disabled"):
        backend.execute(req)


def test_invalid_trust_mode_rejected() -> None:
    with pytest.raises(ValueError, match="Unsupported trust_mode"):
        LinuxSandboxConfig(trust_mode="BYPASS_ALL")


def test_verified_local_fails_closed_when_trust_probe_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "uniexec.platforms.linux.verify_sandbox_trust_posture",
        lambda *_args, **_kwargs: {
            "verified": False,
            "risk_02_status": "OPEN_SAME_UID",
            "checks": {"bwrap_binary": False},
            "reasons": ["bwrap userns probe failed"],
        },
    )
    cfg = LinuxSandboxConfig(
        cgroup_parent="/sys/fs/cgroup/uniexec_test",
        trust_mode="VERIFIED_LOCAL",
    )
    backend = LinuxBubblewrapBackend(cfg)
    req = ExecutionRequest(actor_id="test-actor", task_id="test-task", source="print('hello')", timeout_seconds=2.0)
    with pytest.raises(LinuxIsolationUnavailable, match="TRUST_GATE_FAILED"):
        backend.execute(req)


def test_trust_posture_flags_permissive_state_dir(tmp_path: Path) -> None:
    bad_dir = tmp_path / "open_state"
    bad_dir.mkdir(mode=0o777)
    bad_dir.chmod(0o777)
    res = verify_sandbox_trust_posture(state_dir=bad_dir)
    assert res["verified"] is False
    assert res["checks"]["posix_state_dir"] is False
    assert any("too permissive" in r for r in res["reasons"])
