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


def test_gate_launcher_maps_rpc_fd_to_reserved_descriptor() -> None:
    command = ["/usr/bin/bwrap", "--preserve-fds", "1"]
    launcher = LinuxBubblewrapBackend._build_gate_launcher(command, 9, 11)
    program = launcher[3]
    assert "os.dup2(rpc_fd, 3, inheritable=True)" in program
    assert "os.set_inheritable(3, True)" in program
    assert "os.execv(sys.argv[3], sys.argv[3:])" in program
    compile(program, "<uniexec-gate>", "exec")
    assert launcher[-len(command):] == command


def test_bubblewrap_preserves_rpc_descriptor_only_when_requested(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    backend = LinuxBubblewrapBackend()
    monkeypatch.setattr("uniexec2.platforms.linux.shutil.which", lambda _: "/usr/bin/bwrap")
    monkeypatch.setattr("uniexec2.platforms.linux.sys.platform", "linux")
    monkeypatch.setattr("uniexec2.platforms.linux.sys.executable", "/usr/bin/python3")
    command = backend._build_command(request(), 5.0, preserve_rpc_fd=True)
    assert command[command.index("--preserve-fds") + 1] == "1"
    assert command[command.index("UNIEXEC_RPC_FD") + 1] == "3"


def test_execute_with_session_rejects_inactive_session() -> None:
    from uniexec2.audit import InMemoryAuditSink
    from uniexec2.broker import CapabilityBroker
    from uniexec2.capabilities import CapabilityAuthority
    from uniexec2.policy import DecisionEffect, PolicyDecision
    from uniexec2.session import ExecutionSessionManager

    authority = CapabilityAuthority(b"s" * 32, issuer_id="linux-test")
    audit = InMemoryAuditSink()
    manager = ExecutionSessionManager(
        authority=authority,
        broker=CapabilityBroker(authority, [], audit_sink=audit),
        audit_sink=audit,
    )
    session = manager.open(
        request(),
        PolicyDecision(
            decision_id="inactive",
            effect=DecisionEffect.ALLOW,
            policy_version="test",
            granted_capabilities=frozenset(),
            actor_id="test",
            task_id="task-1",
        ),
        {},
    )
    with pytest.raises(LinuxIsolationUnavailable, match="not active"):
        LinuxBubblewrapBackend().execute_with_session(request(), session)
