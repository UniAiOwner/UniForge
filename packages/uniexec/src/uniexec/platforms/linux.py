"""Linux-first Bubblewrap backend with fail-closed startup and bounded I/O.

Enforces cgroup v2 CPU/memory/PID/IO limits, PR_SET_NO_NEW_PRIVS + libseccomp
strict syscall allowlist (default EPERM), pre-exec PID gating, and bounded streaming I/O.
"""
from __future__ import annotations

import ctypes.util
import logging
import math
import os
import selectors
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

from uniexec.backend import BackendResult
from uniexec.models import ExecutionRequest
from uniexec.platforms.cgroups import CgroupV2Config, CgroupV2Manager, CgroupV2Unavailable
from uniexec.platforms.linux_bootstrap import (
    build_bwrap_args,
    build_gate_launcher,
    build_sandbox_bootstrap,
)
from uniexec.platforms.linux_config import (
    LinuxIsolationUnavailable,
    LinuxPreflightCheck,
    LinuxPreflightReport,
    LinuxSandboxConfig,
    OutputLimitExceeded,
    _check_posix_state_dir,
    verify_sandbox_trust_posture_with_deps,
)
from uniexec.rpc import HostRPCTransport, create_rpc_socketpair
from uniexec.session import ExecutionSession

logger = logging.getLogger(__name__)

__all__ = [
    "LinuxBubblewrapBackend",
    "LinuxIsolationUnavailable",
    "LinuxPreflightCheck",
    "LinuxPreflightReport",
    "LinuxSandboxConfig",
    "OutputLimitExceeded",
    "_check_posix_state_dir",
    "verify_sandbox_trust_posture",
]


def verify_sandbox_trust_posture(
    bubblewrap_path: str = "bwrap",
    state_dir: Path | None = None,
) -> dict[str, object]:
    """Probe host Bubblewrap, user-namespace UID mapping, and optional POSIX state directory."""
    return verify_sandbox_trust_posture_with_deps(
        bubblewrap_path=bubblewrap_path,
        state_dir=state_dir,
        which_fn=shutil.which,
        find_library_fn=ctypes.util.find_library,
        run_fn=subprocess.run,
    )


class LinuxBubblewrapBackend:
    """Execute Python source in a network-isolated Bubblewrap namespace.

    The backend exposes only configured read-only runtime trees and no writable
    scratch filesystem. It never inherits the host environment and never falls back
    to an ordinary subprocess when Bubblewrap is unavailable.
    """

    def __init__(self, config: LinuxSandboxConfig | None = None) -> None:
        self.config = config or LinuxSandboxConfig()

    def preflight(self) -> LinuxPreflightReport:
        """Inspect host prerequisites without creating cgroups or changing settings."""
        checks: list[LinuxPreflightCheck] = []
        is_linux = sys.platform == "linux"
        checks.append(LinuxPreflightCheck(
            "linux_platform", is_linux,
            "Linux host detected" if is_linux else "Linux Bubblewrap requires a Linux host",
        ))
        bwrap = shutil.which(self.config.bubblewrap_path)
        checks.append(LinuxPreflightCheck(
            "bubblewrap", bwrap is not None,
            f"Bubblewrap found at {bwrap}" if bwrap else "Bubblewrap executable was not found",
        ))
        seccomp_library = ctypes.util.find_library("seccomp")
        checks.append(LinuxPreflightCheck(
            "libseccomp", seccomp_library is not None,
            f"libseccomp resolved as {seccomp_library}" if seccomp_library
            else "libseccomp shared library could not be resolved",
        ))
        executable = Path(self.config.python_executable or sys.executable).resolve()
        mounts = tuple(Path(item).resolve() for item in self.config.runtime_mounts)
        runtime_available = (
            executable.is_file()
            and any(executable == mount or mount in executable.parents for mount in mounts)
            and all(mount.is_dir() for mount in mounts)
        )
        checks.append(LinuxPreflightCheck(
            "python_runtime_mounts", runtime_available,
            "Python executable and configured read-only runtime mounts are available"
            if runtime_available
            else "Python executable is outside the configured runtime mounts or a mount is missing",
        ))
        if self.config.trusted_runtime_dir is not None:
            from uniexec.trusted_runtime import verify_trusted_runtime

            rt_res = verify_trusted_runtime(self.config.trusted_runtime_dir)
            checks.append(LinuxPreflightCheck(
                "trusted_runtime",
                rt_res.valid,
                f"Trusted runtime verified ({rt_res.runtime_id} {rt_res.runtime_version})"
                if rt_res.valid
                else f"{rt_res.classification}:{rt_res.error_code}: {rt_res.reason}",
            ))
        parent = Path(self.config.cgroup_parent) if self.config.cgroup_parent else None
        parent_exists = parent is not None and parent.is_dir()
        checks.append(LinuxPreflightCheck(
            "cgroup_parent", parent_exists,
            f"Configured cgroup parent exists: {parent}" if parent_exists
            else "An existing explicit cgroup v2 parent is required",
        ))
        available: set[str] = set()
        enabled: set[str] = set()
        controller_readable = False
        if parent_exists and parent is not None:
            try:
                available = set((parent / "cgroup.controllers").read_text(encoding="ascii").split())
                enabled = set((parent / "cgroup.subtree_control").read_text(encoding="ascii").split())
                controller_readable = True
            except OSError as exc:
                logger.debug("Unable to read cgroup controllers under %s: %s", parent, exc)
        required = {"cpu", "memory", "pids"}
        missing_available = required - available
        checks.append(LinuxPreflightCheck(
            "cgroup_controllers_available",
            controller_readable and not missing_available,
            "Required controllers available: cpu, memory, pids"
            if controller_readable and not missing_available
            else "Required cgroup controllers are unavailable or cannot be read: "
            + ", ".join(sorted(missing_available or required)),
        ))
        missing_enabled = required - enabled
        checks.append(LinuxPreflightCheck(
            "cgroup_controllers_delegated",
            controller_readable and not missing_enabled,
            "cpu, memory, and pids are enabled for child cgroups"
            if controller_readable and not missing_enabled
            else "Controllers not enabled for delegated children: "
            + ", ".join(sorted(missing_enabled or required)),
        ))
        writable = bool(
            parent_exists and parent is not None and os.access(parent, os.W_OK | os.X_OK)
        )
        checks.append(LinuxPreflightCheck(
            "cgroup_parent_permissions", writable,
            "Process has write/search access to the configured parent"
            if writable
            else "Configured cgroup parent is not writable/searchable by this process",
        ))
        return LinuxPreflightReport(tuple(checks))

    @property
    def security_profile(self) -> str:
        return "linux-bubblewrap-cgroupv2-seccomp-allowlist-unshare-all-rlimits-bounded-io-v4"

    def _build_command(
        self,
        request: ExecutionRequest,
        timeout_seconds: float,
        *,
        preserve_rpc_fd: bool = False,
    ) -> list[str]:
        bwrap = shutil.which(self.config.bubblewrap_path)
        if bwrap is None:
            raise LinuxIsolationUnavailable("Bubblewrap executable was not found")
        if sys.platform != "linux":
            raise LinuxIsolationUnavailable("Linux Bubblewrap backend requires Linux")

        rt_res = None
        if self.config.trusted_runtime_dir is not None:
            from uniexec.trusted_runtime import verify_trusted_runtime

            rt_res = verify_trusted_runtime(self.config.trusted_runtime_dir)
            if not rt_res.valid:
                raise LinuxIsolationUnavailable(
                    f"{rt_res.classification}:{rt_res.error_code}: {rt_res.reason}"
                )

        executable = Path(self.config.python_executable or sys.executable).resolve()
        bootstrap = build_sandbox_bootstrap(
            self.config,
            timeout_seconds,
            preserve_rpc_fd=preserve_rpc_fd,
        )
        return build_bwrap_args(
            self.config,
            bwrap=bwrap,
            executable=executable,
            rt_res=rt_res,
            bootstrap=bootstrap,
            preserve_rpc_fd=preserve_rpc_fd,
        )

    @staticmethod
    def _build_gate_launcher(
        command: list[str],
        gate_fd: int,
        workload_fd: int | None = None,
    ) -> list[str]:
        """Wait for cgroup attachment, then map only the RPC endpoint to fd 3."""
        return build_gate_launcher(
            command,
            gate_fd,
            workload_fd,
            python_executable=sys.executable,
        )

    def execute(self, request: ExecutionRequest) -> BackendResult:
        return self._execute(request, session=None)

    def execute_with_session(
        self,
        request: ExecutionRequest,
        session: ExecutionSession,
    ) -> BackendResult:
        """Execute with a host-owned RPC gateway bound to the active session."""
        if not isinstance(session, ExecutionSession):
            raise TypeError("an active host execution session is required")
        if session.state.value != "ACTIVE":
            raise LinuxIsolationUnavailable("Host execution session is not active")
        return self._execute(request, session=session)

    def _execute(
        self,
        request: ExecutionRequest,
        *,
        session: ExecutionSession | None,
    ) -> BackendResult:
        if sys.platform != "linux":
            raise LinuxIsolationUnavailable("Linux Bubblewrap backend requires Linux")
        if not self.config.allow_unverified_for_testing:
            if self.config.trust_mode == "VERIFIED_LOCAL":
                posture = verify_sandbox_trust_posture(self.config.bubblewrap_path)
                if not posture["verified"]:
                    raise LinuxIsolationUnavailable(
                        f"TRUST_GATE_FAILED: {'; '.join(posture['reasons'])}"
                    )
            else:
                raise LinuxIsolationUnavailable(
                    "Backend is experimental and disabled; explicit testing opt-in or VERIFIED_LOCAL trust posture is required"
                )
        source = request.source.encode("utf-8")
        if len(source) > request.max_source_bytes:
            raise ValueError("Source exceeds request byte limit")
        timeout = min(request.timeout_seconds, self.config.max_timeout_seconds)
        if not math.isfinite(timeout) or timeout <= 0:
            raise ValueError("Execution timeout must be finite and positive")

        if self.config.cgroup_parent is None:
            raise LinuxIsolationUnavailable(
                "A delegated cgroup v2 parent is required; workload limits cannot be guaranteed"
            )
        cgroup_config = CgroupV2Config(
            parent=self.config.cgroup_parent,
            memory_max_bytes=self.config.max_memory_bytes,
            cpu_quota_us=self.config.cpu_quota_us,
            cpu_period_us=self.config.cpu_period_us,
            pids_max=self.config.max_processes,
        )
        command = self._build_command(request, timeout, preserve_rpc_fd=session is not None)
        cgroup = None
        limits = self.config
        started = time.monotonic()
        process: subprocess.Popen[bytes] | None = None
        selector: selectors.DefaultSelector | None = None
        stdout = bytearray()
        stderr = bytearray()
        gate_read_fd = -1
        gate_write_fd = -1
        host_rpc: socket.socket | None = None
        workload_rpc: socket.socket | None = None
        rpc_thread: threading.Thread | None = None
        rpc_errors: list[BaseException] = []
        try:
            cgroup = CgroupV2Manager(cgroup_config).create()
            selector = selectors.DefaultSelector()
            if session is not None:
                host_rpc, workload_rpc = create_rpc_socketpair()

                def serve_rpc() -> None:
                    assert host_rpc is not None
                    try:
                        HostRPCTransport(session, timeout_seconds=60.0).serve_connection(host_rpc)
                    except (OSError, TimeoutError):
                        return
                    except BaseException as exc:  # fail closed on gateway failure
                        rpc_errors.append(exc)

                rpc_thread = threading.Thread(target=serve_rpc, name="uniexec-rpc", daemon=True)
                rpc_thread.start()
            gate_read_fd, gate_write_fd = os.pipe()
            workload_fd = workload_rpc.fileno() if workload_rpc is not None else None
            launcher = self._build_gate_launcher(command, gate_read_fd, workload_fd)
            pass_fds = (gate_read_fd,) if workload_fd is None else (gate_read_fd, workload_fd)
            try:
                process = subprocess.Popen(
                    launcher,
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    bufsize=0,
                    close_fds=True,
                    pass_fds=pass_fds,
                    start_new_session=True,
                    env={"PATH": os.defpath},
                )
            finally:
                os.close(gate_read_fd)
                gate_read_fd = -1
            if workload_rpc is not None:
                workload_rpc.close()
                workload_rpc = None
            cgroup.attach(process.pid)
            os.write(gate_write_fd, b"G")
            os.close(gate_write_fd)
            gate_write_fd = -1
            assert process.stdin is not None and process.stdout is not None and process.stderr is not None
            stdin_view = memoryview(source)
            stdin_offset = 0
            stdin_fd = process.stdin.fileno()
            os.set_blocking(stdin_fd, False)
            if stdin_offset < len(stdin_view):
                selector.register(process.stdin, selectors.EVENT_WRITE, "stdin")
            else:
                process.stdin.close()
            selector.register(process.stdout, selectors.EVENT_READ, stdout)
            selector.register(process.stderr, selectors.EVENT_READ, stderr)
            deadline = started + timeout
            while selector.get_map():
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise TimeoutError("Execution time budget exceeded")
                for key, _ in selector.select(min(remaining, 0.1)):
                    if key.data == "stdin":
                        try:
                            written = os.write(key.fd, stdin_view[stdin_offset:])
                            stdin_offset += written
                        except BlockingIOError:
                            continue
                        except BrokenPipeError:
                            selector.unregister(key.fileobj)
                            key.fileobj.close()
                            continue
                        if stdin_offset >= len(stdin_view):
                            selector.unregister(key.fileobj)
                            key.fileobj.close()
                        continue
                    chunk = os.read(key.fd, 65536)
                    if not chunk:
                        selector.unregister(key.fileobj)
                        key.fileobj.close()
                        continue
                    target = key.data
                    if len(stdout) + len(stderr) + len(chunk) > limits.max_output_bytes:
                        raise OutputLimitExceeded("Combined output byte budget exceeded")
                    target.extend(chunk)
                if process.poll() is not None and not selector.get_map():
                    break
            return_code = process.wait(timeout=max(0.01, deadline - time.monotonic()))
            elapsed = (time.monotonic() - started) * 1000
            if return_code != 0:
                raise RuntimeError(f"Sandbox process exited with status {return_code}")
            if rpc_errors:
                raise LinuxIsolationUnavailable("Host RPC gateway failed during execution")
            return BackendResult(
                stdout=stdout.decode("utf-8", errors="replace"),
                stderr=stderr.decode("utf-8", errors="replace"),
                duration_ms=elapsed,
            )
        except BaseException:
            if cgroup is not None:
                try:
                    cgroup.kill()
                except CgroupV2Unavailable as cg_exc:
                    logger.debug("Ignoring cgroup kill failure during abort: %s", cg_exc)
            if process is not None and process.poll() is None:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError as proc_exc:
                    logger.debug("Process group %s already exited: %s", process.pid, proc_exc)
                process.wait()
            raise
        finally:
            if workload_rpc is not None:
                workload_rpc.close()
            if host_rpc is not None:
                try:
                    host_rpc.shutdown(socket.SHUT_RDWR)
                except OSError as sock_exc:
                    logger.debug("Ignoring host RPC socket shutdown error: %s", sock_exc)
                host_rpc.close()
            if rpc_thread is not None:
                rpc_thread.join(timeout=1.0)
            if gate_read_fd >= 0:
                os.close(gate_read_fd)
            if gate_write_fd >= 0:
                os.close(gate_write_fd)
            if selector is not None:
                selector.close()
            if process is not None:
                for stream in (process.stdin, process.stdout, process.stderr):
                    if stream is not None and not stream.closed:
                        stream.close()
            if cgroup is not None:
                cgroup.close()
