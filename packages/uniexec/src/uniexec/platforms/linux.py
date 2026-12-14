"""Linux-first Bubblewrap backend with fail-closed startup and bounded I/O.

Enforces cgroup v2 CPU/memory/PID/IO limits, PR_SET_NO_NEW_PRIVS + libseccomp
strict syscall allowlist (default EPERM), pre-exec PID gating, and bounded streaming I/O.
"""
from __future__ import annotations

import ctypes.util
import logging
import math
import os

logger = logging.getLogger(__name__)
import selectors
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path

from uniexec.backend import BackendResult
from uniexec.models import ExecutionRequest
from uniexec.platforms.cgroups import CgroupV2Config, CgroupV2Manager, CgroupV2Unavailable
from uniexec.rpc import HostRPCTransport, create_rpc_socketpair
from uniexec.session import ExecutionSession


class LinuxIsolationUnavailable(RuntimeError):
    """Raised when the host cannot provide the required Linux isolation."""


_NON_POSIX_FS_TYPES = frozenset({"fuseblk", "ntfs", "ntfs3", "vfat", "exfat", "msdos", "cifs", "smb3"})


def _check_posix_state_dir(state_dir: Path) -> tuple[bool, str]:
    resolved = state_dir.resolve()
    mounts = Path("/proc/mounts")
    if mounts.is_file():
        best_len = -1
        best_fs = "unknown"
        target_str = str(resolved)
        for line in mounts.read_text(encoding="utf-8", errors="ignore").splitlines():
            parts = line.split()
            if len(parts) < 3:
                continue
            mp, fstype = parts[1], parts[2]
            if (target_str == mp or target_str.startswith(mp.rstrip("/") + "/")) and len(mp) > best_len:
                best_len = len(mp)
                best_fs = fstype
        if best_fs in _NON_POSIX_FS_TYPES:
            return False, f"state_dir resides on non-POSIX filesystem ({best_fs})"
    if resolved.exists():
        mode = resolved.stat().st_mode
        if (mode & 0o077) != 0:
            return False, f"state_dir permissions too permissive ({oct(mode & 0o777)}, expected 0o700)"
    return True, "ok"


def verify_sandbox_trust_posture(
    bubblewrap_path: str = "bwrap",
    state_dir: Path | None = None,
) -> dict[str, object]:
    """Probe host Bubblewrap, user-namespace UID mapping, and optional POSIX state directory."""
    reasons: list[str] = []
    bwrap_resolved = shutil.which(bubblewrap_path)
    bwrap_ok = bwrap_resolved is not None
    if not bwrap_ok:
        reasons.append(f"bubblewrap binary not found: {bubblewrap_path}")

    userns_ok = False
    seccomp_ok = bool(ctypes.util.find_library("seccomp"))
    if not seccomp_ok:
        reasons.append("libseccomp shared library unavailable")

    if bwrap_ok and bwrap_resolved is not None:
        probe_cmd = [
            bwrap_resolved,
            "--unshare-user",
            "--uid",
            "65534",
            "--gid",
            "65534",
            "--ro-bind",
            "/usr",
            "/usr",
            "--ro-bind",
            "/lib",
            "/lib",
        ]
        if Path("/lib64").exists():
            probe_cmd.extend(["--ro-bind", "/lib64", "/lib64"])
        probe_cmd.extend(["--clearenv", "/usr/bin/true"])
        try:
            proc = subprocess.run(probe_cmd, capture_output=True, text=True, timeout=5, check=False)
            userns_ok = proc.returncode == 0
            if not userns_ok:
                reasons.append(f"bwrap userns probe failed: {proc.stderr.strip() or proc.returncode}")
        except (OSError, subprocess.SubprocessError) as exc:
            reasons.append(f"bwrap userns probe error: {exc}")

    state_ok = True
    if state_dir is not None:
        state_ok, state_reason = _check_posix_state_dir(state_dir)
        if not state_ok:
            reasons.append(state_reason)

    verified = bwrap_ok and userns_ok and seccomp_ok and state_ok
    return {
        "verified": verified,
        "risk_02_status": "MITIGATED_USERNS_LOCAL" if userns_ok else "OPEN_SAME_UID",
        "checks": {
            "bwrap_binary": bwrap_ok,
            "userns_uid_isolation": userns_ok,
            "libseccomp": seccomp_ok,
            "posix_state_dir": state_ok,
        },
        "reasons": reasons,
    }


class OutputLimitExceeded(RuntimeError):
    """Raised when combined stdout/stderr exceeds the configured byte budget."""


@dataclass(frozen=True, slots=True)
class LinuxPreflightCheck:
    """One read-only host readiness check."""

    name: str
    passed: bool
    detail: str


@dataclass(frozen=True, slots=True)
class LinuxPreflightReport:
    """Read-only assessment of prerequisites for experimental Linux execution."""

    checks: tuple[LinuxPreflightCheck, ...]

    @property
    def ready(self) -> bool:
        return all(check.passed for check in self.checks)

    @property
    def failures(self) -> tuple[LinuxPreflightCheck, ...]:
        return tuple(check for check in self.checks if not check.passed)


@dataclass(frozen=True, slots=True)
class LinuxSandboxConfig:
    bubblewrap_path: str = "bwrap"
    runtime_mounts: tuple[str, ...] = ("/usr", "/lib", "/lib64")
    max_timeout_seconds: float = 10.0
    max_memory_bytes: int = 256 * 1024 * 1024
    max_file_bytes: int = 1 * 1024 * 1024
    max_open_files: int = 64
    max_output_bytes: int = 1 * 1024 * 1024
    cgroup_parent: str | None = None
    max_processes: int = 32
    cpu_quota_us: int = 50_000
    cpu_period_us: int = 100_000
    allow_unverified_for_testing: bool = False
    trust_mode: str = "FAIL_CLOSED"
    python_executable: str | None = None
    workspace_ro_dir: str | None = None
    enable_scratch_tmp: bool = False
    scratch_tmp_bytes: int = 32 * 1024 * 1024
    trusted_runtime_dir: str | None = None

    def __post_init__(self) -> None:
        if self.trust_mode not in {"FAIL_CLOSED", "VERIFIED_LOCAL", "TESTING_OPT_IN"}:
            raise ValueError(f"Unsupported trust_mode: {self.trust_mode}")
        if not self.bubblewrap_path:
            raise ValueError("bubblewrap_path must not be empty")
        if not math.isfinite(self.max_timeout_seconds) or self.max_timeout_seconds <= 0:
            raise ValueError("max_timeout_seconds must be finite and positive")
        for name in (
            "max_memory_bytes",
            "max_file_bytes",
            "max_open_files",
            "max_output_bytes",
            "max_processes",
            "cpu_quota_us",
            "cpu_period_us",
            "scratch_tmp_bytes",
        ):
            if getattr(self, name) <= 0:
                raise ValueError(f"{name} must be positive")
        if self.cpu_quota_us > self.cpu_period_us:
            raise ValueError("cpu quota must not exceed cpu period")
        if self.cgroup_parent is not None and not Path(self.cgroup_parent).is_absolute():
            raise ValueError("cgroup_parent must be an absolute delegated path")
        if self.workspace_ro_dir is not None:
            if not self.workspace_ro_dir:
                raise ValueError("workspace_ro_dir must not be empty")
            ws_path = Path(self.workspace_ro_dir)
            if not ws_path.is_absolute():
                raise ValueError("workspace_ro_dir must be an absolute path")
            if ".." in ws_path.parts:
                raise ValueError("workspace_ro_dir must not contain '..' traversal")
            ws_resolved = ws_path.resolve()
            forbidden = {Path("/"), Path("/proc"), Path("/dev"), Path("/sys"), Path("/etc"), Path("/root"), Path("/usr"), Path("/lib"), Path("/lib64"), Path("/bin"), Path("/sbin"), Path("/var"), Path("/run"), Path("/boot")}
            if ws_resolved in forbidden or any(f != Path("/") and f in ws_resolved.parents for f in forbidden):
                raise ValueError("workspace_ro_dir must not target a system root directory")
        if self.trusted_runtime_dir is not None:
            if not self.trusted_runtime_dir:
                raise ValueError("trusted_runtime_dir must not be empty")
            rt_path = Path(self.trusted_runtime_dir)
            if not rt_path.is_absolute():
                raise ValueError("trusted_runtime_dir must be an absolute path")
            if ".." in rt_path.parts:
                raise ValueError("trusted_runtime_dir must not contain '..' traversal")
        if not self.runtime_mounts:
            raise ValueError("at least one explicit runtime mount is required")
        for mount in self.runtime_mounts:
            path = Path(mount)
            if not path.is_absolute():
                raise ValueError("runtime mounts must be absolute paths")
            resolved = path.resolve()
            if resolved == Path("/"):
                raise ValueError("runtime mounts must never expose the host root")
            if len(resolved.parts) < 2 or resolved.parts[1] not in {"usr", "lib", "lib64"}:
                raise ValueError("runtime mounts are restricted to /usr, /lib, and /lib64 trees")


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
        requested_mounts = [Path(item).resolve() for item in self.config.runtime_mounts]
        # A parent mount already exposes its descendants; avoid nested mounts
        # that would otherwise try to create targets inside a read-only mount.
        mounts = [
            mount for mount in requested_mounts
            if not any(parent != mount and parent in mount.parents for parent in requested_mounts)
        ]
        if rt_res is None and not any(executable == root or root in executable.parents for root in mounts):
            raise LinuxIsolationUnavailable("Python runtime is outside configured read-only mounts")
        for mount in mounts:
            if not mount.exists() or not mount.is_dir():
                raise LinuxIsolationUnavailable(f"Required runtime mount is unavailable: {mount}")

        args = [
            bwrap,
            "--die-with-parent",
            "--new-session",
            "--unshare-all",
            "--clearenv",
        ]
        created_dirs: set[str] = set()
        for mount in sorted(mounts, key=lambda item: (len(item.parts), str(item))):
            for parent in reversed(mount.parents):
                if parent == Path("/"):
                    continue
                parent_name = str(parent)
                if parent_name not in created_dirs:
                    args.extend(["--dir", parent_name])
                    created_dirs.add(parent_name)
            mount_name = str(mount)
            if mount_name not in created_dirs:
                args.extend(["--dir", mount_name])
                created_dirs.add(mount_name)
            args.extend(["--ro-bind", mount_name, mount_name])
        # Preserve standard runtime symlink aliases after mounting their targets.
        # Path.resolve() above canonicalizes /lib, /lib64, and /bin on usr-merged
        # systems; without recreating those aliases, ELF PT_INTERP paths such as
        # /lib64/ld-linux-x86-64.so.2 disappear inside the sandbox.
        for alias in (Path("/lib"), Path("/lib64"), Path("/bin")):
            if not alias.is_symlink():
                continue
            try:
                target = alias.resolve(strict=True)
            except OSError:
                continue
            if not any(target == root or root in target.parents for root in mounts):
                continue
            args.extend(["--symlink", str(target), str(alias)])
        if self.config.enable_scratch_tmp:
            args.extend(["--size", str(self.config.scratch_tmp_bytes), "--tmpfs", "/tmp"])

        if rt_res is not None:
            rt_root = Path(rt_res.runtime_dir)
            for parent in reversed(rt_root.parents):
                if parent == Path("/"):
                    continue
                parent_name = str(parent)
                if parent_name not in created_dirs:
                    args.extend(["--dir", parent_name])
                    created_dirs.add(parent_name)
            rt_name = str(rt_root)
            if rt_name not in created_dirs:
                args.extend(["--dir", rt_name])
                created_dirs.add(rt_name)
            args.extend(["--ro-bind", rt_name, rt_name])

        ws_resolved: Path | None = None
        if self.config.workspace_ro_dir is not None:
            try:
                ws_resolved = Path(self.config.workspace_ro_dir).resolve(strict=True)
            except OSError as exc:
                raise LinuxIsolationUnavailable(f"Configured workspace_ro_dir is unavailable: {exc}") from exc
            if not ws_resolved.is_dir():
                raise LinuxIsolationUnavailable("Configured workspace_ro_dir is not a directory")
            forbidden = {Path("/"), Path("/proc"), Path("/dev"), Path("/sys"), Path("/etc"), Path("/root"), Path("/usr"), Path("/lib"), Path("/lib64"), Path("/bin"), Path("/sbin"), Path("/var"), Path("/run"), Path("/boot")}
            if ws_resolved in forbidden or any(f != Path("/") and f in ws_resolved.parents for f in forbidden):
                raise LinuxIsolationUnavailable("Configured workspace_ro_dir targets a forbidden system directory")
            for parent in reversed(ws_resolved.parents):
                if parent == Path("/"):
                    continue
                parent_name = str(parent)
                if parent_name not in created_dirs or parent_name.startswith("/tmp"):
                    args.extend(["--dir", parent_name])
                    created_dirs.add(parent_name)
            ws_name = str(ws_resolved)
            if ws_name not in created_dirs or ws_name.startswith("/tmp"):
                args.extend(["--dir", ws_name])
                created_dirs.add(ws_name)
            args.extend(["--ro-bind", ws_name, ws_name])

        cpu_seconds = max(1, math.ceil(timeout_seconds))
        bootstrap_lines = [
            "import ctypes, errno, json, math, os, resource, socket, struct, sys, threading, uuid",
            "resource.setrlimit(resource.RLIMIT_CORE, (0, 0))",
            f"resource.setrlimit(resource.RLIMIT_CPU, ({cpu_seconds}, {cpu_seconds}))",
            f"resource.setrlimit(resource.RLIMIT_FSIZE, ({self.config.max_file_bytes}, {self.config.max_file_bytes}))",
            f"resource.setrlimit(resource.RLIMIT_NOFILE, ({self.config.max_open_files}, {self.config.max_open_files}))",
            f"resource.setrlimit(resource.RLIMIT_AS, ({self.config.max_memory_bytes}, {self.config.max_memory_bytes}))",
            "libc = ctypes.CDLL(None, use_errno=True)",
            "libc.prctl.argtypes = [ctypes.c_int, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong]",
            "libc.prctl.restype = ctypes.c_int",
            "if libc.prctl(38, 1, 0, 0, 0) != 0: raise OSError(ctypes.get_errno(), 'PR_SET_NO_NEW_PRIVS failed')",
            "seccomp = ctypes.CDLL('libseccomp.so.2', use_errno=True)",
            "seccomp.seccomp_init.argtypes = [ctypes.c_uint32]",
            "seccomp.seccomp_init.restype = ctypes.c_void_p",
            "seccomp.seccomp_syscall_resolve_name.argtypes = [ctypes.c_char_p]",
            "seccomp.seccomp_syscall_resolve_name.restype = ctypes.c_int",
            "seccomp.seccomp_rule_add.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_int, ctypes.c_uint]",
            "seccomp.seccomp_rule_add.restype = ctypes.c_int",
            "seccomp.seccomp_load.argtypes = [ctypes.c_void_p]",
            "seccomp.seccomp_load.restype = ctypes.c_int",
            "seccomp.seccomp_release.argtypes = [ctypes.c_void_p]",
            "seccomp.seccomp_release.restype = None",
            "ctx = seccomp.seccomp_init(0x00050000 | errno.EPERM)",
            "if not ctx: raise RuntimeError('seccomp_init failed')",
            "allowed = (",
            "    'read', 'write', 'readv', 'writev', 'pread64', 'pwrite64', 'close', 'close_range',",
            "    'dup', 'dup2', 'dup3', 'fcntl', 'ioctl', 'lseek', 'pipe', 'pipe2', 'poll', 'ppoll',",
            "    'select', 'pselect6', 'epoll_create', 'epoll_create1', 'epoll_ctl', 'epoll_wait', 'epoll_pwait',",
            "    'eventfd', 'eventfd2', 'socket', 'connect', 'recvfrom', 'recvmsg', 'sendto', 'sendmsg',",
            "    'shutdown', 'getsockname', 'getpeername', 'getsockopt', 'setsockopt',",
            "    'openat', 'openat2', 'open', 'stat', 'fstat', 'lstat', 'newfstatat', 'statx',",
            "    'access', 'faccessat', 'faccessat2', 'readlink', 'readlinkat', 'getcwd', 'getdents',",
            "    'getdents64', 'chdir', 'fchdir', 'umask', 'statfs', 'fstatfs',",
            "    'brk', 'mmap', 'munmap', 'mprotect', 'mremap', 'madvise', 'mlock', 'munlock',",
            "    'clone', 'clone3', 'fork', 'vfork', 'set_tid_address', 'set_robust_list', 'get_robust_list',",
            "    'rseq', 'futex', 'futex_waitv', 'exit', 'exit_group', 'wait4', 'waitid',",
            "    'getpid', 'getppid', 'gettid', 'getuid', 'geteuid', 'getgid', 'getegid',",
            "    'getresuid', 'getresgid', 'getgroups', 'uname', 'sysinfo', 'prlimit64', 'getrlimit',",
            "    'getrusage', 'prctl', 'arch_prctl', 'rt_sigaction', 'rt_sigprocmask', 'rt_sigreturn',",
            "    'sigaltstack', 'tgkill', 'tkill', 'kill', 'clock_gettime', 'clock_getres',",
            "    'clock_nanosleep', 'gettimeofday', 'nanosleep', 'getrandom', 'sched_yield', 'sched_getaffinity',",
            *(
                (
                    "    'mkdir', 'mkdirat', 'rmdir', 'unlink', 'unlinkat', 'rename', 'renameat', 'renameat2',",
                )
                if self.config.trusted_runtime_dir
                else ()
            ),
            ")",
            "required = {'read', 'write', 'exit', 'exit_group', 'brk', 'mmap', 'futex'}",
            "try:",
            "    resolved = set()",
            "    for name in allowed:",
            "        number = seccomp.seccomp_syscall_resolve_name(name.encode())",
            "        if number < 0:",
            "            if name in required: raise RuntimeError('required seccomp syscall missing: ' + name)",
            "            continue",
            "        result = seccomp.seccomp_rule_add(ctx, 0x7fff0000, number, 0)",
            "        if result != 0: raise OSError(-result, 'seccomp rule rejected: ' + name)",
            "        resolved.add(name)",
            "    if not required.issubset(resolved): raise RuntimeError('seccomp baseline incomplete')",
            "    result = seccomp.seccomp_load(ctx)",
            "    if result != 0: raise OSError(-result, 'seccomp_load failed')",
            "finally:",
            "    seccomp.seccomp_release(ctx)",
        ]
        if preserve_rpc_fd:
            bootstrap_lines.extend([
                "if 'UNIEXEC_RPC_FD' in os.environ:",
                "    _rpc_socket = socket.socket(fileno=int(os.environ['UNIEXEC_RPC_FD']))",
                "    _rpc_lock = threading.Lock()",
                "    def _rpc_unique_object(pairs):",
                "        result = {}",
                "        for key, value in pairs:",
                "            if key in result: raise ValueError('duplicate RPC JSON key')",
                "            result[key] = value",
                "        return result",
                "    def _rpc_reject_constant(value): raise ValueError('non-finite RPC JSON number')",
                "    def _rpc_validate_json(value, depth=0):",
                "        if depth > 16: raise ValueError('RPC JSON nesting limit exceeded')",
                "        if value is None or type(value) in (str, bool, int): return",
                "        if type(value) is float:",
                "            if not math.isfinite(value): raise ValueError('non-finite RPC JSON number')",
                "            return",
                "        if isinstance(value, list):",
                "            for item in value: _rpc_validate_json(item, depth + 1)",
                "            return",
                "        if isinstance(value, dict):",
                "            if any(not isinstance(key, str) for key in value): raise ValueError('invalid RPC JSON key')",
                "            for item in value.values(): _rpc_validate_json(item, depth + 1)",
                "            return",
                "        raise ValueError('value is not JSON-compatible')",
                "    def uniexec_rpc(action_id, arguments):",
                "        if not isinstance(action_id, str) or not action_id or len(action_id) > 128 or any(ord(char) < 33 or ord(char) > 126 for char in action_id):",
                "            raise ValueError('invalid RPC action_id')",
                "        if not isinstance(arguments, dict): raise TypeError('RPC arguments must be a dict')",
                "        _rpc_validate_json(arguments)",
                "        request_id = uuid.uuid4().hex",
                "        payload = json.dumps({'request_id': request_id, 'action_id': action_id, 'arguments': arguments}, separators=(',', ':'), allow_nan=False).encode('utf-8')",
                "        if not payload or len(payload) > 65536: raise ValueError('RPC request exceeds frame limit')",
                "        with _rpc_lock:",
                "            _rpc_socket.settimeout(2.0)",
                "            _rpc_socket.sendall(struct.pack('!I', len(payload)) + payload)",
                "            header = bytearray()",
                "            while len(header) < 4:",
                "                chunk = _rpc_socket.recv(4 - len(header))",
                "                if not chunk: raise ConnectionError('RPC host closed the channel')",
                "                header.extend(chunk)",
                "            length = struct.unpack('!I', header)[0]",
                "            if length < 1 or length > 65536: raise ValueError('invalid RPC response frame length')",
                "            response_bytes = bytearray()",
                "            while len(response_bytes) < length:",
                "                chunk = _rpc_socket.recv(length - len(response_bytes))",
                "                if not chunk: raise ConnectionError('truncated RPC response')",
                "                response_bytes.extend(chunk)",
                "            response = json.loads(response_bytes.decode('utf-8'), object_pairs_hook=_rpc_unique_object, parse_constant=_rpc_reject_constant)",
                "            _rpc_validate_json(response)",
                "            if not isinstance(response, dict) or response.get('request_id') != request_id: raise ValueError('RPC response correlation failed')",
                "            if response.get('ok') is True and set(response) == {'request_id', 'ok', 'result'}: return response['result']",
                "            if response.get('ok') is False and set(response) == {'request_id', 'ok', 'error'}:",
                "                error = response['error']",
                "                if isinstance(error, dict) and set(error) == {'code', 'message'} and isinstance(error['code'], str) and isinstance(error['message'], str): raise RuntimeError(error['code'] + ': ' + error['message'])",
                "            raise ValueError('invalid RPC response schema')",
            ])
        bootstrap_lines.append("exec(compile(sys.stdin.read(), '<untrusted>', 'exec'))")
        bootstrap = "\n".join(bootstrap_lines)
        workdir = str(ws_resolved) if ws_resolved is not None else "/"
        home_dir = "/tmp" if self.config.enable_scratch_tmp else "/nonexistent"
        tmpdir = "/tmp" if self.config.enable_scratch_tmp else "/nonexistent"
        args.extend([
            "--proc", "/proc",
            "--dev", "/dev",
            "--remount-ro", "/",
            "--remount-ro", "/proc",
            "--remount-ro", "/dev",
            "--chdir", workdir,
            "--setenv", "PATH", "/usr/bin:/usr/local/bin",
            "--setenv", "HOME", home_dir,
            "--setenv", "TMPDIR", tmpdir,
            "--setenv", "LANG", "C.UTF-8",
        ])
        if self.config.enable_scratch_tmp:
            args.extend([
                "--setenv", "PYTHONDONTWRITEBYTECODE", "1",
                "--setenv", "PYTEST_ADDOPTS", "-p no:cacheprovider",
            ])
        if rt_res is not None:
            args.extend(["--setenv", "PYTEST_DISABLE_PLUGIN_AUTOLOAD", "1"])
        if preserve_rpc_fd:
            args.extend(["--setenv", "UNIEXEC_RPC_FD", "3"])
        if rt_res is not None:
            args.extend([
                "--",
                rt_res.python_executable,
                "-I",
                "-c",
                bootstrap,
            ])
        else:
            args.extend([
                "--",
                str(executable),
                "-I",
                "-S",
                "-c",
                bootstrap,
            ])
        return args

    @staticmethod
    def _build_gate_launcher(
        command: list[str],
        gate_fd: int,
        workload_fd: int | None = None,
    ) -> list[str]:
        """Wait for cgroup attachment, then map only the RPC endpoint to fd 3."""
        gate_program = (
            "import os, sys\n"
            "fd = int(sys.argv[1])\n"
            "token = os.read(fd, 1)\n"
            "os.close(fd)\n"
            "if token != b'G':\n"
            "    os._exit(125)\n"
        )
        command_index = 2
        if workload_fd is not None:
            gate_program += (
                "rpc_fd = int(sys.argv[2])\n"
                "if rpc_fd != 3: os.dup2(rpc_fd, 3, inheritable=True)\n"
                "else: os.set_inheritable(3, True)\n"
                "if rpc_fd != 3: os.close(rpc_fd)\n"
            )
            command_index = 3
        gate_program += (
            f"os.execv(sys.argv[{command_index}], sys.argv[{command_index}:])\n"
        )
        launcher_args = [sys.executable, "-I", "-c", gate_program, str(gate_fd)]
        if workload_fd is not None:
            launcher_args.append(str(workload_fd))
        return [*launcher_args, *command]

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
            # The trusted gate helper has no workload children and waits here.
            # Attach its PID before it execs Bubblewrap or any untrusted workload.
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
