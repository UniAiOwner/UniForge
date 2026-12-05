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
    with pytest.raises(ValueError, match="host root"):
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
    monkeypatch.setattr("uniexec2.platforms.linux.sys.executable", "/usr/bin/python3")
    executable = Path("/usr/bin/python3").resolve()
    command = backend._build_command(request(), 5.0)
    assert "--unshare-all" in command
    assert "--clearenv" in command
    assert "--cap-drop" not in command
    assert "--ro-bind" in command
    assert command.count("--remount-ro") == 3
    assert "--tmpfs" not in command
    assert "--chdir" in command and "/" in command
    assert "--unshare-net" not in command  # --unshare-all includes the network namespace
    assert any("resource.setrlimit" in part for part in command)
    assert any("libseccomp.so.2" in part for part in command)
    assert any("PR_SET_NO_NEW_PRIVS" in part for part in command)
    assert any("seccomp_load" in part for part in command)
    assert any("required seccomp syscall missing" in part for part in command)
    bootstrap = command[command.index("-c") + 1]
    compile(bootstrap, "<uniexec-bootstrap>", "exec")
    assert str(executable) in command


def test_missing_bubblewrap_fails_closed(monkeypatch: pytest.MonkeyPatch) -> None:
    backend = LinuxBubblewrapBackend()
    monkeypatch.setattr("uniexec2.platforms.linux.shutil.which", lambda _: None)
    monkeypatch.setattr("uniexec2.platforms.linux.sys.platform", "linux")
    with pytest.raises(LinuxIsolationUnavailable, match="not found"):
        backend._build_command(request(), 5.0)


def test_backend_execution_is_disabled_without_explicit_testing_opt_in(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    backend = LinuxBubblewrapBackend()
    monkeypatch.setattr("uniexec2.platforms.linux.sys.platform", "linux")
    assert backend.config.allow_unverified_for_testing is False
    with pytest.raises(LinuxIsolationUnavailable, match="disabled"):
        backend.execute(request())


def test_backend_profile_marks_cgroup_and_seccomp_as_experimental() -> None:
    backend = LinuxBubblewrapBackend()
    assert "cgroupv2" in backend.security_profile
    assert "seccomp-denylist" in backend.security_profile
    assert "experimental" in backend.security_profile


def test_backend_requires_delegated_cgroup_parent_even_with_testing_opt_in(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    backend = LinuxBubblewrapBackend(
        LinuxSandboxConfig(allow_unverified_for_testing=True)
    )
    monkeypatch.setattr("uniexec2.platforms.linux.sys.platform", "linux")
    with pytest.raises(LinuxIsolationUnavailable, match="delegated cgroup v2"):
        backend.execute(request())


def test_gate_launcher_waits_for_explicit_cgroup_attach_token() -> None:
    command = ["/usr/bin/bwrap", "--unshare-all"]
    launcher = LinuxBubblewrapBackend._build_gate_launcher(command, 9)
    program = launcher[3]
    assert "os.read(fd, 1)" in program
    assert "token != b'G'" in program
    assert "os.execv(sys.argv[2], sys.argv[2:])" in program
    compile(program, "<uniexec-gate>", "exec")
    assert launcher[-len(command):] == command
