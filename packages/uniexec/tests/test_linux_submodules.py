"""Contract tests for modularized Linux platform submodules."""
from __future__ import annotations

from pathlib import Path

from uniexec.platforms.linux import (
    LinuxBubblewrapBackend,
    LinuxIsolationUnavailable,
    LinuxSandboxConfig,
    verify_sandbox_trust_posture,
)
from uniexec.platforms.linux_bootstrap import (
    build_bwrap_args,
    build_gate_launcher,
    build_sandbox_bootstrap,
)
from uniexec.platforms.linux_config import (
    LinuxPreflightCheck,
    LinuxPreflightReport,
    OutputLimitExceeded,
    verify_sandbox_trust_posture_with_deps,
)


def test_linux_config_contracts() -> None:
    cfg = LinuxSandboxConfig(max_timeout_seconds=5.0)
    assert cfg.trust_mode == "FAIL_CLOSED"
    report = LinuxPreflightReport(checks=(LinuxPreflightCheck("ok", True, "ok"),))
    assert report.ready is True
    assert report.failures == ()
    assert issubclass(LinuxIsolationUnavailable, RuntimeError)
    assert issubclass(OutputLimitExceeded, RuntimeError)
    posture = verify_sandbox_trust_posture_with_deps(
        which_fn=lambda _: None,
        find_library_fn=lambda _: None,
    )
    assert posture["verified"] is False
    assert callable(verify_sandbox_trust_posture)


def test_linux_bootstrap_contracts(tmp_path: Path) -> None:
    cfg = LinuxSandboxConfig(enable_scratch_tmp=True)
    bootstrap = build_sandbox_bootstrap(cfg, 5.0, preserve_rpc_fd=True)
    assert "seccomp_init" in bootstrap
    assert "uniexec_rpc" in bootstrap

    launcher = build_gate_launcher(["/usr/bin/bwrap"], gate_fd=4, workload_fd=5, python_executable="/usr/bin/python3")
    assert launcher[0] == "/usr/bin/python3"
    assert launcher[-1] == "/usr/bin/bwrap"

    args = build_bwrap_args(
        cfg,
        bwrap="/usr/bin/bwrap",
        executable=Path("/usr/bin/python3"),
        rt_res=None,
        bootstrap=bootstrap,
        preserve_rpc_fd=False,
    )
    assert args[0] == "/usr/bin/bwrap"
    assert "--unshare-all" in args
    assert LinuxBubblewrapBackend(cfg).config is cfg
