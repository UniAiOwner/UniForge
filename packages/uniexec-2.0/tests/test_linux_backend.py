from __future__ import annotations

from pathlib import Path

import pytest

from uniexec2.models import ExecutionRequest
from uniexec2.platforms.linux import (
    LinuxBubblewrapBackend,
    LinuxIsolationUnavailable,
    LinuxSandboxConfig,
)


def request() -> ExecutionRequest:
    return ExecutionRequest(source="print('hello')", actor_id="test", task_id="task-1")


def test_config_rejects_root_mount() -> None:
    with pytest.raises(ValueError, match="never root"):
        LinuxSandboxConfig(runtime_mounts=("/",))


def test_config_rejects_unapproved_mount_tree() -> None:
    with pytest.raises(ValueError, match="restricted"):
        LinuxSandboxConfig(runtime_mounts=("/home/user",))


def test_config_rejects_path_traversal_mount() -> None:
    with pytest.raises(ValueError, match="restricted"):
        LinuxSandboxConfig(runtime_mounts=("/usr/../etc",))


def test_config_rejects_empty_mount_list() -> None:
    with pytest.raises(ValueError, match="at least one"):
        LinuxSandboxConfig(runtime_mounts=())


def test_command_contains_isolation_and_no_inherited_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    backend = LinuxBubblewrapBackend()
    monkeypatch.setattr("uniexec2.platforms.linux.shutil.which", lambda _: "/usr/bin/bwrap")
    monkeypatch.setattr("uniexec2.platforms.linux.sys.platform", "linux")
    executable = Path(__import__("sys").executable).resolve()
    mounts = tuple(path for path in ("/usr", "/lib", "/lib64") if Path(path).is_dir())
    if not any(
        executable == Path(m).resolve() or Path(m).resolve() in executable.parents
        for m in mounts
    ):
        pytest.skip("Python interpreter is not under configured system runtime roots")
    command = backend._build_command(request())
    assert "--unshare-all" in command
    assert "--clearenv" in command
    assert "--cap-drop" not in command
    assert "--ro-bind" in command
    assert "--tmpfs" not in command
    assert "--chdir" in command and "/" in command
    assert "--unshare-net" not in command  # --unshare-all includes the network namespace
    assert str(executable) in command


def test_missing_bubblewrap_fails_closed(monkeypatch: pytest.MonkeyPatch) -> None:
    backend = LinuxBubblewrapBackend()
    monkeypatch.setattr("uniexec2.platforms.linux.shutil.which", lambda _: None)
    monkeypatch.setattr("uniexec2.platforms.linux.sys.platform", "linux")
    with pytest.raises(LinuxIsolationUnavailable, match="not found"):
        backend._build_command(request())


def test_backend_execution_is_disabled_without_explicit_testing_opt_in(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    backend = LinuxBubblewrapBackend()
    monkeypatch.setattr("uniexec2.platforms.linux.sys.platform", "linux")
    assert backend.config.allow_unverified_for_testing is False
    with pytest.raises(LinuxIsolationUnavailable, match="disabled"):
        backend.execute(request())


def test_backend_does_not_claim_cgroups_or_seccomp() -> None:
    backend = LinuxBubblewrapBackend()
    assert "cgroups" not in backend.security_profile
    assert "seccomp" not in backend.security_profile
