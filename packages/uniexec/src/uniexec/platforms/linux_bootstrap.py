"""Bubblewrap command, seccomp bootstrap, and gate-launcher builders."""
from __future__ import annotations

import math
from pathlib import Path
from typing import Any

from uniexec.platforms.linux_config import LinuxIsolationUnavailable, LinuxSandboxConfig

_FORBIDDEN_WORKSPACE_DIRS = {
    Path("/"), Path("/proc"), Path("/dev"), Path("/sys"), Path("/etc"),
    Path("/root"), Path("/usr"), Path("/lib"), Path("/lib64"), Path("/bin"),
    Path("/sbin"), Path("/var"), Path("/run"), Path("/boot"),
}


def build_sandbox_bootstrap(
    config: LinuxSandboxConfig,
    timeout_seconds: float,
    *,
    preserve_rpc_fd: bool,
) -> str:
    """Build the in-sandbox Python bootstrap configuring rlimits, seccomp, and optional RPC."""
    cpu_seconds = max(1, math.ceil(timeout_seconds))
    bootstrap_lines = [
        "import ctypes, errno, json, math, os, resource, socket, struct, sys, threading, uuid",
        "resource.setrlimit(resource.RLIMIT_CORE, (0, 0))",
        f"resource.setrlimit(resource.RLIMIT_CPU, ({cpu_seconds}, {cpu_seconds}))",
        f"resource.setrlimit(resource.RLIMIT_FSIZE, ({config.max_file_bytes}, {config.max_file_bytes}))",
        f"resource.setrlimit(resource.RLIMIT_NOFILE, ({config.max_open_files}, {config.max_open_files}))",
        f"resource.setrlimit(resource.RLIMIT_AS, ({config.max_memory_bytes}, {config.max_memory_bytes}))",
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
            if config.trusted_runtime_dir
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
    return "\n".join(bootstrap_lines)


def _append_ro_bind_with_parents(
    args: list[str],
    created_dirs: set[str],
    target_path: Path,
    *,
    allow_tmp_recreate: bool = False,
) -> None:
    for parent in reversed(target_path.parents):
        if parent == Path("/"):
            continue
        parent_name = str(parent)
        if parent_name not in created_dirs or (allow_tmp_recreate and parent_name.startswith("/tmp")):
            args.extend(["--dir", parent_name])
            created_dirs.add(parent_name)
    target_name = str(target_path)
    if target_name not in created_dirs or (allow_tmp_recreate and target_name.startswith("/tmp")):
        args.extend(["--dir", target_name])
        created_dirs.add(target_name)
    args.extend(["--ro-bind", target_name, target_name])


def build_bwrap_args(
    config: LinuxSandboxConfig,
    *,
    bwrap: str,
    executable: Path,
    rt_res: Any,
    bootstrap: str,
    preserve_rpc_fd: bool,
) -> list[str]:
    """Assemble the complete Bubblewrap CLI argument vector."""
    requested_mounts = [Path(item).resolve() for item in config.runtime_mounts]
    mounts = [
        mount for mount in requested_mounts
        if not any(parent != mount and parent in mount.parents for parent in requested_mounts)
    ]
    if rt_res is None and not any(executable == root or root in executable.parents for root in mounts):
        raise LinuxIsolationUnavailable("Python runtime is outside configured read-only mounts")
    for mount in mounts:
        if not mount.exists() or not mount.is_dir():
            raise LinuxIsolationUnavailable(f"Required runtime mount is unavailable: {mount}")

    args = [bwrap, "--die-with-parent", "--new-session", "--unshare-all", "--clearenv"]
    created_dirs: set[str] = set()
    for mount in sorted(mounts, key=lambda item: (len(item.parts), str(item))):
        _append_ro_bind_with_parents(args, created_dirs, mount)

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
    if config.enable_scratch_tmp:
        args.extend(["--size", str(config.scratch_tmp_bytes), "--tmpfs", "/tmp"])

    if rt_res is not None:
        _append_ro_bind_with_parents(args, created_dirs, Path(rt_res.runtime_dir))

    ws_resolved: Path | None = None
    if config.workspace_ro_dir is not None:
        try:
            ws_resolved = Path(config.workspace_ro_dir).resolve(strict=True)
        except OSError as exc:
            raise LinuxIsolationUnavailable(f"Configured workspace_ro_dir is unavailable: {exc}") from exc
        if not ws_resolved.is_dir():
            raise LinuxIsolationUnavailable("Configured workspace_ro_dir is not a directory")
        if ws_resolved in _FORBIDDEN_WORKSPACE_DIRS or any(
            f != Path("/") and f in ws_resolved.parents for f in _FORBIDDEN_WORKSPACE_DIRS
        ):
            raise LinuxIsolationUnavailable("Configured workspace_ro_dir targets a forbidden system directory")
        _append_ro_bind_with_parents(args, created_dirs, ws_resolved, allow_tmp_recreate=True)

    workdir = str(ws_resolved) if ws_resolved is not None else "/"
    home_dir = "/tmp" if config.enable_scratch_tmp else "/nonexistent"
    tmpdir = "/tmp" if config.enable_scratch_tmp else "/nonexistent"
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
    if config.enable_scratch_tmp:
        args.extend([
            "--setenv", "PYTHONDONTWRITEBYTECODE", "1",
            "--setenv", "PYTEST_ADDOPTS", "-p no:cacheprovider",
        ])
    if rt_res is not None:
        args.extend(["--setenv", "PYTEST_DISABLE_PLUGIN_AUTOLOAD", "1"])
    if preserve_rpc_fd:
        args.extend(["--setenv", "UNIEXEC_RPC_FD", "3"])
    if rt_res is not None:
        args.extend(["--", rt_res.python_executable, "-I", "-c", bootstrap])
    else:
        args.extend(["--", str(executable), "-I", "-S", "-c", bootstrap])
    return args


def build_gate_launcher(
    command: list[str],
    gate_fd: int,
    workload_fd: int | None = None,
    *,
    python_executable: str,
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
    gate_program += f"os.execv(sys.argv[{command_index}], sys.argv[{command_index}:])\n"
    launcher_args = [python_executable, "-I", "-c", gate_program, str(gate_fd)]
    if workload_fd is not None:
        launcher_args.append(str(workload_fd))
    return [*launcher_args, *command]
