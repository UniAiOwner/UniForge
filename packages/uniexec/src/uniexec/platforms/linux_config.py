"""Configuration, preflight models, and trust-posture checks for Linux Bubblewrap."""
from __future__ import annotations

import ctypes.util
import math
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable


class LinuxIsolationUnavailable(RuntimeError):
    """Raised when the host cannot provide the required Linux isolation."""


class OutputLimitExceeded(RuntimeError):
    """Raised when combined stdout/stderr exceeds the configured byte budget."""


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


def verify_sandbox_trust_posture_with_deps(
    bubblewrap_path: str = "bwrap",
    state_dir: Path | None = None,
    *,
    which_fn: Callable[[str], str | None] = shutil.which,
    find_library_fn: Callable[[str], str | None] = ctypes.util.find_library,
    run_fn: Callable[..., Any] = subprocess.run,
) -> dict[str, object]:
    """Probe host Bubblewrap, user-namespace UID mapping, and optional POSIX state directory."""
    reasons: list[str] = []
    bwrap_resolved = which_fn(bubblewrap_path)
    bwrap_ok = bwrap_resolved is not None
    if not bwrap_ok:
        reasons.append(f"bubblewrap binary not found: {bubblewrap_path}")

    userns_ok = False
    seccomp_ok = bool(find_library_fn("seccomp"))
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
            proc = run_fn(probe_cmd, capture_output=True, text=True, timeout=5, check=False)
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
            forbidden = {
                Path("/"), Path("/proc"), Path("/dev"), Path("/sys"), Path("/etc"),
                Path("/root"), Path("/usr"), Path("/lib"), Path("/lib64"), Path("/bin"),
                Path("/sbin"), Path("/var"), Path("/run"), Path("/boot"),
            }
            if ws_resolved in forbidden or any(f != Path("/") and f in ws_resolved.parents for f in forbidden):
                raise ValueError("workspace_ro_dir must not target a system root directory")
        if self.trusted_runtime_dir is not None:
            if not self.trusted_runtime_dir:
                raise ValueError("trusted_runtime_dir must not be empty")
            rt_path = Path(self.trusted_runtime_dir)
            if not rt_path.is_absolute():
                raise ValueError("trusted_runtime_dir must not be an absolute path" if False else "trusted_runtime_dir must be an absolute path")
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
