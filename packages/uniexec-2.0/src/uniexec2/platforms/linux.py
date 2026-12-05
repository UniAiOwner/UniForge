"""Linux-first Bubblewrap backend with fail-closed startup and bounded I/O.

This is an initial isolation layer, not a production security certification.
It does not yet provide cgroups v2, seccomp, durable audit, or aggregate
process-tree resource accounting.
"""
from __future__ import annotations

import math
import os
try:
    import resource
except ImportError:  # pragma: no cover - unavailable on non-POSIX hosts
    resource = None  # type: ignore[assignment]
import selectors
import shutil
import signal
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path

from uniexec2.backend import BackendResult
from uniexec2.models import ExecutionRequest


class LinuxIsolationUnavailable(RuntimeError):
    """Raised when the host cannot provide the required Linux isolation."""


class OutputLimitExceeded(RuntimeError):
    """Raised when combined stdout/stderr exceeds the configured byte budget."""


@dataclass(frozen=True, slots=True)
class LinuxSandboxConfig:
    bubblewrap_path: str = "bwrap"
    runtime_mounts: tuple[str, ...] = ("/usr", "/lib", "/lib64")
    max_timeout_seconds: float = 10.0
    max_memory_bytes: int = 256 * 1024 * 1024
    max_file_bytes: int = 1 * 1024 * 1024
    max_open_files: int = 64
    max_output_bytes: int = 1 * 1024 * 1024
    allow_unverified_for_testing: bool = False

    def __post_init__(self) -> None:
        if not self.bubblewrap_path:
            raise ValueError("bubblewrap_path must not be empty")
        if not math.isfinite(self.max_timeout_seconds) or self.max_timeout_seconds <= 0:
            raise ValueError("max_timeout_seconds must be finite and positive")
        for name in ("max_memory_bytes", "max_file_bytes", "max_open_files", "max_output_bytes"):
            if getattr(self, name) <= 0:
                raise ValueError(f"{name} must be positive")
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
    scratch filesystem. It never inherits the host environment and never falls back It never inherits the host environment and never falls back
    to an ordinary subprocess when Bubblewrap is unavailable.
    """

    def __init__(self, config: LinuxSandboxConfig | None = None) -> None:
        self.config = config or LinuxSandboxConfig()

    @property
    def security_profile(self) -> str:
        return "linux-bubblewrap-unshare-all-rlimits-bounded-io-experimental-v1"

    def _build_command(self, request: ExecutionRequest) -> list[str]:
        bwrap = shutil.which(self.config.bubblewrap_path)
        if bwrap is None:
            raise LinuxIsolationUnavailable("Bubblewrap executable was not found")
        if sys.platform != "linux":
            raise LinuxIsolationUnavailable("Linux Bubblewrap backend requires Linux")

        executable = Path(sys.executable).resolve()
        requested_mounts = [Path(item).resolve() for item in self.config.runtime_mounts]
        # A parent mount already exposes its descendants; avoid nested mounts
        # that would otherwise try to create targets inside a read-only mount.
        mounts = [
            mount for mount in requested_mounts
            if not any(parent != mount and parent in mount.parents for parent in requested_mounts)
        ]
        if not any(executable == root or root in executable.parents for root in mounts):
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
        args.extend([
            "--proc", "/proc",
            "--dev", "/dev",
            "--chdir", "/",
            "--setenv", "PATH", "/usr/bin:/usr/local/bin",
            "--setenv", "HOME", "/nonexistent",
            "--setenv", "TMPDIR", "/nonexistent",
            "--setenv", "LANG", "C.UTF-8",
            "--",
            str(executable),
            "-I",
            "-S",
            "-c",
            "import sys; exec(compile(sys.stdin.read(), '<untrusted>', 'exec'))",
        ])
        return args

    def execute(self, request: ExecutionRequest) -> BackendResult:
        if sys.platform != "linux":
            raise LinuxIsolationUnavailable("Linux Bubblewrap backend requires Linux")
        if not self.config.allow_unverified_for_testing:
            raise LinuxIsolationUnavailable(
                "Backend is experimental and disabled; explicit testing opt-in is required"
            )
        source = request.source.encode("utf-8")
        if len(source) > request.max_source_bytes:
            raise ValueError("Source exceeds request byte limit")
        timeout = min(request.timeout_seconds, self.config.max_timeout_seconds)
        if not math.isfinite(timeout) or timeout <= 0:
            raise ValueError("Execution timeout must be finite and positive")

        command = self._build_command(request)
        limits = self.config

        if resource is None:
            raise LinuxIsolationUnavailable("POSIX resource limits are unavailable on this host")

        def apply_limits() -> None:
            resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
            cpu_seconds = max(1, math.ceil(timeout))
            resource.setrlimit(resource.RLIMIT_CPU, (cpu_seconds, cpu_seconds))
            resource.setrlimit(
                resource.RLIMIT_FSIZE, (limits.max_file_bytes, limits.max_file_bytes)
            )
            resource.setrlimit(
                resource.RLIMIT_NOFILE, (limits.max_open_files, limits.max_open_files)
            )
            if hasattr(resource, "RLIMIT_AS"):
                resource.setrlimit(
                    resource.RLIMIT_AS, (limits.max_memory_bytes, limits.max_memory_bytes)
                )

        started = time.monotonic()
        process = subprocess.Popen(
            command,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            bufsize=0,
            close_fds=True,
            start_new_session=True,
            preexec_fn=apply_limits,
        )
        stdout = bytearray()
        stderr = bytearray()
        selector = selectors.DefaultSelector()
        try:
            assert process.stdin is not None
            process.stdin.write(source)
            process.stdin.close()
            assert process.stdout is not None and process.stderr is not None
            selector.register(process.stdout, selectors.EVENT_READ, stdout)
            selector.register(process.stderr, selectors.EVENT_READ, stderr)
            deadline = started + timeout
            while selector.get_map():
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise TimeoutError("Execution time budget exceeded")
                for key, _ in selector.select(min(remaining, 0.1)):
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
            return BackendResult(
                stdout=stdout.decode("utf-8", errors="replace"),
                stderr=stderr.decode("utf-8", errors="replace"),
                duration_ms=elapsed,
            )
        except BaseException:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.wait()
            raise
        finally:
            selector.close()
