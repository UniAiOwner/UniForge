from __future__ import annotations

from pathlib import Path

import pytest

from uniexec.models import ExecutionRequest
from uniexec.platforms.linux import (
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
    monkeypatch.setattr("uniexec.platforms.linux.shutil.which", lambda _: "/usr/bin/bwrap")
    monkeypatch.setattr("uniexec.platforms.linux.sys.platform", "linux")
    monkeypatch.setattr("uniexec.platforms.linux.sys.executable", "/usr/bin/python3")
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


def test_command_recreates_usr_merge_runtime_symlink_aliases(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    backend = LinuxBubblewrapBackend()
    monkeypatch.setattr("uniexec.platforms.linux.shutil.which", lambda _: "/usr/bin/bwrap")
    monkeypatch.setattr("uniexec.platforms.linux.sys.platform", "linux")
    monkeypatch.setattr("uniexec.platforms.linux.sys.executable", "/usr/bin/python3")

    original_resolve = Path.resolve
    original_is_symlink = Path.is_symlink

    def resolve_with_lib64_alias(self: Path, strict: bool = False) -> Path:
        if self == Path("/lib64"):
            return Path("/usr/lib64")
        return original_resolve(self, strict=strict)

    def is_symlink_with_lib64_alias(self: Path) -> bool:
        if self == Path("/lib64"):
            return True
        return original_is_symlink(self)

    monkeypatch.setattr(Path, "resolve", resolve_with_lib64_alias)
    monkeypatch.setattr(Path, "is_symlink", is_symlink_with_lib64_alias)

    command = backend._build_command(request(), 5.0)

    assert any(
        command[index : index + 3] == ["--symlink", "/usr/lib64", "/lib64"]
        for index, item in enumerate(command)
        if item == "--symlink"
    )
    assert command[command.index("--ro-bind") + 1 : command.index("--ro-bind") + 3] == [
        "/usr", "/usr"
    ]


def test_missing_bubblewrap_fails_closed(monkeypatch: pytest.MonkeyPatch) -> None:
    backend = LinuxBubblewrapBackend()
    monkeypatch.setattr("uniexec.platforms.linux.shutil.which", lambda _: None)
    monkeypatch.setattr("uniexec.platforms.linux.sys.platform", "linux")
    with pytest.raises(LinuxIsolationUnavailable, match="not found"):
        backend._build_command(request(), 5.0)


def test_backend_execution_is_disabled_without_explicit_testing_opt_in(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    backend = LinuxBubblewrapBackend()
    monkeypatch.setattr("uniexec.platforms.linux.sys.platform", "linux")
    assert backend.config.allow_unverified_for_testing is False
    with pytest.raises(LinuxIsolationUnavailable, match="disabled"):
        backend.execute(request())


def test_backend_profile_marks_cgroup_and_seccomp_allowlist() -> None:
    backend = LinuxBubblewrapBackend()
    assert "cgroupv2" in backend.security_profile
    assert "seccomp-allowlist" in backend.security_profile


def test_workspace_ro_dir_confinement_rejects_invalid_paths(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="absolute"):
        LinuxSandboxConfig(workspace_ro_dir="relative/ws")
    with pytest.raises(ValueError, match="traversal"):
        LinuxSandboxConfig(workspace_ro_dir=f"{tmp_path}/../escape")
    with pytest.raises(ValueError, match="system root"):
        LinuxSandboxConfig(workspace_ro_dir="/etc")


def test_command_mounts_workspace_ro_and_scratch_tmp(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    ws = tmp_path / "proj"
    ws.mkdir()
    monkeypatch.setattr("uniexec.platforms.linux.shutil.which", lambda _: "/usr/bin/bwrap")
    backend = LinuxBubblewrapBackend(
        LinuxSandboxConfig(
            runtime_mounts=("/usr",),
            python_executable="/usr/bin/python3",
            workspace_ro_dir=str(ws),
            enable_scratch_tmp=True,
            scratch_tmp_bytes=16 * 1024 * 1024,
        )
    )
    cmd = backend._build_command(request(), timeout_seconds=5.0)
    ws_str = str(ws.resolve())
    assert "--ro-bind" in cmd and ws_str in cmd
    assert cmd[cmd.index("--chdir") + 1] == ws_str
    assert cmd[cmd.index("--size") + 1] == str(16 * 1024 * 1024)
    assert cmd[cmd.index("--tmpfs") + 1] == "/tmp"
    assert "PYTHONDONTWRITEBYTECODE" in cmd


def test_backend_requires_delegated_cgroup_parent_even_with_testing_opt_in(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    backend = LinuxBubblewrapBackend(
        LinuxSandboxConfig(allow_unverified_for_testing=True)
    )
    monkeypatch.setattr("uniexec.platforms.linux.sys.platform", "linux")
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
    command = ["/usr/bin/bwrap", "--setenv", "UNIEXEC_RPC_FD", "3"]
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
    monkeypatch.setattr("uniexec.platforms.linux.shutil.which", lambda _: "/usr/bin/bwrap")
    monkeypatch.setattr("uniexec.platforms.linux.sys.platform", "linux")
    monkeypatch.setattr("uniexec.platforms.linux.sys.executable", "/usr/bin/python3")
    command = backend._build_command(request(), 5.0, preserve_rpc_fd=True)
    assert "--preserve-fds" not in command
    assert command[command.index("UNIEXEC_RPC_FD") + 1] == "3"


def test_execute_with_session_rejects_inactive_session() -> None:
    from uniexec.audit import InMemoryAuditSink
    from uniexec.broker import CapabilityBroker
    from uniexec.capabilities import CapabilityAuthority
    from uniexec.policy import DecisionEffect, PolicyDecision
    from uniexec.session import ExecutionSessionManager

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

def test_workload_bootstrap_exposes_rpc_helper_only_for_session_commands(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    backend = LinuxBubblewrapBackend()
    monkeypatch.setattr("uniexec.platforms.linux.shutil.which", lambda _: "/usr/bin/bwrap")
    monkeypatch.setattr("uniexec.platforms.linux.sys.platform", "linux")
    monkeypatch.setattr("uniexec.platforms.linux.sys.executable", "/usr/bin/python3")

    ordinary = backend._build_command(request(), 5.0)
    session = backend._build_command(request(), 5.0, preserve_rpc_fd=True)
    ordinary_bootstrap = ordinary[ordinary.index("-c") + 1]
    session_bootstrap = session[session.index("-c") + 1]

    assert "def uniexec_rpc(action_id, arguments):" not in ordinary_bootstrap
    assert "def uniexec_rpc(action_id, arguments):" in session_bootstrap
    assert "UNIEXEC_RPC_FD" in session_bootstrap
    assert "RPC response correlation failed" in session_bootstrap
    assert "object_pairs_hook=_rpc_unique_object" in session_bootstrap
    assert "_rpc_validate_json(response)" in session_bootstrap
    assert "RPC JSON nesting limit exceeded" in session_bootstrap
    assert "non-finite RPC JSON number" in session_bootstrap
    compile(session_bootstrap, "<uniexec-rpc-bootstrap>", "exec")


def test_gate_launcher_passes_connected_rpc_descriptor_to_child() -> None:
    import os
    import socket
    import subprocess
    import sys

    host, workload = socket.socketpair()
    gate_read, gate_write = os.pipe()
    child_code = (
        "import os, socket; "
        "s=socket.socket(fileno=3); "
        "print(os.environ.get('UNIEXEC_RPC_FD')); "
        "s.sendall(b'ping'); "
        "print(s.recv(4).decode())"
    )
    command = [sys.executable, "-I", "-c", child_code]
    launcher = LinuxBubblewrapBackend._build_gate_launcher(
        command, gate_read, workload.fileno()
    )
    process = subprocess.Popen(
        launcher,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        close_fds=True,
        pass_fds=(gate_read, workload.fileno()),
    )
    os.close(gate_read)
    workload.close()
    try:
        os.write(gate_write, b"G")
        os.close(gate_write)
        assert host.recv(4) == b"ping"
        host.sendall(b"pong")
        stdout, stderr = process.communicate(timeout=5)
        assert process.returncode == 0, stderr
        assert stdout.splitlines() == ["None", "pong"]
    finally:
        host.close()
        if process.poll() is None:
            process.kill()
            process.wait()

def test_preflight_reports_ready_without_mutating_host(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    parent = tmp_path / "delegated"
    parent.mkdir()
    (parent / "cgroup.controllers").write_text("cpu memory pids\n", encoding="ascii")
    (parent / "cgroup.subtree_control").write_text("cpu memory pids\n", encoding="ascii")
    monkeypatch.setattr("uniexec.platforms.linux.sys.platform", "linux")
    monkeypatch.setattr("uniexec.platforms.linux.sys.executable", "/usr/bin/python3")
    monkeypatch.setattr(
        "uniexec.platforms.linux.Path.is_file",
        lambda self: self.parent == Path("/usr/bin") and self.name.startswith("python3"),
    )
    monkeypatch.setattr("uniexec.platforms.linux.shutil.which", lambda _: "/usr/bin/bwrap")
    monkeypatch.setattr("uniexec.platforms.linux.ctypes.util.find_library", lambda _: "libseccomp.so.2")
    backend = LinuxBubblewrapBackend(
        LinuxSandboxConfig(cgroup_parent=str(parent), runtime_mounts=("/usr",))
    )

    report = backend.preflight()

    assert report.ready, report.failures
    assert not report.failures
    assert {check.name for check in report.checks} == {
        "linux_platform",
        "bubblewrap",
        "libseccomp",
        "python_runtime_mounts",
        "cgroup_parent",
        "cgroup_controllers_available",
        "cgroup_controllers_delegated",
        "cgroup_parent_permissions",
    }
    assert sorted(item.name for item in parent.iterdir()) == [
        "cgroup.controllers",
        "cgroup.subtree_control",
    ]


def test_preflight_reports_missing_delegated_controllers(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    parent = tmp_path / "delegated"
    parent.mkdir()
    (parent / "cgroup.controllers").write_text("memory pids\n", encoding="ascii")
    (parent / "cgroup.subtree_control").write_text("memory pids\n", encoding="ascii")
    monkeypatch.setattr("uniexec.platforms.linux.sys.platform", "linux")
    monkeypatch.setattr("uniexec.platforms.linux.sys.executable", "/usr/bin/python3")
    monkeypatch.setattr(
        "uniexec.platforms.linux.Path.is_file",
        lambda self: self.parent == Path("/usr/bin") and self.name.startswith("python3"),
    )
    monkeypatch.setattr("uniexec.platforms.linux.shutil.which", lambda _: "/usr/bin/bwrap")
    monkeypatch.setattr("uniexec.platforms.linux.ctypes.util.find_library", lambda _: "libseccomp.so.2")
    backend = LinuxBubblewrapBackend(
        LinuxSandboxConfig(cgroup_parent=str(parent), runtime_mounts=("/usr",))
    )

    report = backend.preflight()

    assert not report.ready
    failed = {check.name: check.detail for check in report.failures}
    assert "cgroup_controllers_available" in failed
    assert "cpu" in failed["cgroup_controllers_available"]
    assert "cgroup_controllers_delegated" in failed
