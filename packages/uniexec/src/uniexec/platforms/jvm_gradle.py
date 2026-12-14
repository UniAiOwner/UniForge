"""Dedicated Bubblewrap JVM/Android SDK Sandbox Profile for UniExec (ODE-018).

Isolates Android/Gradle builds inside Bubblewrap (--unshare-pid, --unshare-net,
read-only JDK/SDK/Gradle caches, isolated writable GRADLE_USER_HOME) with
bounded timeouts and strict no-host-fallback guarantees.
"""

from __future__ import annotations

import shutil
import subprocess
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional


@dataclass(frozen=True)
class GradleSandboxResult:
    passed: bool
    exit_code: int
    stdout: str
    stderr: str
    duration_ms: float
    backend_name: str = "JvmGradleBubblewrapRunner"
    timed_out: bool = False
    error_code: Optional[str] = None
    error_message: Optional[str] = None


class JvmGradleBubblewrapRunner:
    """Runs offline Gradle tasks inside a dedicated Bubblewrap JVM/Android SDK sandbox."""

    def __init__(
        self,
        *,
        project_root: Path,
        java_home: Path = Path("/usr/lib/jvm/java-21-openjdk-amd64"),
        android_home: Optional[Path] = None,
        gradle_home_ro: Optional[Path] = None,
        timeout_seconds: float = 300.0,
        memory_max: str = "6G",
        cpu_quota: str = "200%",
        tasks_max: int = 256,
        use_systemd_cgroup: bool = True,
    ) -> None:
        self.project_root = Path(project_root).resolve()
        self.java_home = java_home
        self.android_home = android_home or (Path.home() / "Android" / "Sdk")
        self.gradle_home_ro = gradle_home_ro or (Path.home() / ".gradle")
        self.timeout_seconds = float(timeout_seconds)
        self.memory_max = memory_max
        self.cpu_quota = cpu_quota
        self.tasks_max = int(tasks_max)
        self.use_systemd_cgroup = bool(use_systemd_cgroup)

    def _find_gradle_bin(self) -> Optional[Path]:
        dists = self.gradle_home_ro / "wrapper" / "dists"
        if not dists.is_dir():
            return None
        for p in sorted(dists.rglob("bin/gradle")):
            if p.is_file():
                return p
        return None

    def preflight(self) -> tuple[bool, List[str]]:
        failures: List[str] = []
        if shutil.which("bwrap") is None:
            failures.append("bwrap binary not found on host")
        if not self.java_home.is_dir():
            failures.append(f"JAVA_HOME missing: {self.java_home}")
        if not self.android_home.is_dir():
            failures.append(f"ANDROID_HOME missing: {self.android_home}")
        if not (self.gradle_home_ro / "caches").is_dir():
            failures.append(f"Offline Gradle caches missing: {self.gradle_home_ro / 'caches'}")
        if self._find_gradle_bin() is None:
            failures.append("Pre-cached offline Gradle binary not found in wrapper/dists")
        if not (self.project_root / "settings.gradle.kts").is_file() and not (self.project_root / "settings.gradle").is_file():
            failures.append(f"Not a Gradle project root: {self.project_root}")
        return len(failures) == 0, failures

    def run_gradle(self, gradle_args: List[str], *, timeout_seconds: Optional[float] = None) -> GradleSandboxResult:
        ok, failures = self.preflight()
        if not ok:
            return GradleSandboxResult(
                passed=False,
                exit_code=1,
                stdout="",
                stderr="",
                duration_ms=0.0,
                error_code="SANDBOX_PREFLIGHT_FAILED",
                error_message="; ".join(failures),
            )

        gradle_bin = self._find_gradle_bin()
        assert gradle_bin is not None
        eff_timeout = float(timeout_seconds if timeout_seconds is not None else self.timeout_seconds)

        with tempfile.TemporaryDirectory(prefix="uniexec_gradle_") as td:
            isolated_home = Path(td)
            ro_cache_mount = "/opt/gradle-ro-cache"
            host_debug_ks = Path.home() / ".android" / "debug.keystore"
            ks_binds: List[str] = []
            if host_debug_ks.is_file():
                (isolated_home / ".android").mkdir(parents=True, exist_ok=True)
                (isolated_home / ".android" / "debug.keystore").touch()
                ks_binds = ["--ro-bind", str(host_debug_ks), str(isolated_home / ".android" / "debug.keystore")]

            cmd: List[str] = [
                "bwrap",
                "--ro-bind", "/usr", "/usr",
                "--ro-bind", "/lib", "/lib",
                "--ro-bind", "/lib64", "/lib64",
                "--ro-bind", "/bin", "/bin",
                "--ro-bind", "/etc", "/etc",
                "--ro-bind", str(self.android_home), str(self.android_home),
                "--ro-bind", str(self.gradle_home_ro / "wrapper"), str(self.gradle_home_ro / "wrapper"),
                "--ro-bind", str(self.gradle_home_ro / "caches"), ro_cache_mount,
                "--tmpfs", "/tmp",
                "--bind", str(isolated_home), str(isolated_home),
                *ks_binds,
                "--bind", str(self.project_root), str(self.project_root),
                "--proc", "/proc",
                "--dev", "/dev",
                "--unshare-pid",
                "--unshare-net",
                "--die-with-parent",
                "--clearenv",
                "--setenv", "PATH", f"{self.java_home}/bin:/usr/local/bin:/usr/bin:/bin",
                "--setenv", "LANG", "C.UTF-8",
                "--setenv", "LC_ALL", "C.UTF-8",
                "--setenv", "HOME", str(isolated_home),
                "--setenv", "ANDROID_USER_HOME", str(isolated_home / ".android"),
                "--setenv", "JAVA_TOOL_OPTIONS", f"-Duser.home={isolated_home}",
                "--setenv", "GRADLE_USER_HOME", str(isolated_home),
                "--setenv", "GRADLE_RO_DEP_CACHE", ro_cache_mount,
                "--setenv", "JAVA_HOME", str(self.java_home),
                "--setenv", "ANDROID_HOME", str(self.android_home),
                "--chdir", str(self.project_root),
                str(gradle_bin),
                "--no-daemon",
                "--offline",
                "--console=plain",
                *gradle_args,
            ]
            if self.use_systemd_cgroup and shutil.which("systemd-run") is not None:
                cmd = [
                    "systemd-run",
                    "--user",
                    "--scope",
                    "--quiet",
                    "-p", f"MemoryMax={self.memory_max}",
                    "-p", f"CPUQuota={self.cpu_quota}",
                    "-p", f"TasksMax={self.tasks_max}",
                    "--",
                    *cmd,
                ]
            t0 = time.monotonic()
            try:
                proc = subprocess.run(
                    cmd,
                    capture_output=True,
                    text=True,
                    timeout=eff_timeout,
                )
                dur_ms = (time.monotonic() - t0) * 1000.0
                return GradleSandboxResult(
                    passed=(proc.returncode == 0),
                    exit_code=int(proc.returncode),
                    stdout=proc.stdout[-16000:],
                    stderr=proc.stderr[-8000:],
                    duration_ms=dur_ms,
                    error_code=None if proc.returncode == 0 else "GRADLE_BUILD_FAILED",
                    error_message=None if proc.returncode == 0 else f"Gradle exited with code {proc.returncode}",
                )
            except subprocess.TimeoutExpired as exc:
                dur_ms = (time.monotonic() - t0) * 1000.0
                return GradleSandboxResult(
                    passed=False,
                    exit_code=124,
                    stdout=(exc.stdout or "")[-8000:] if isinstance(exc.stdout, str) else "",
                    stderr=(exc.stderr or "")[-4000:] if isinstance(exc.stderr, str) else "",
                    duration_ms=dur_ms,
                    timed_out=True,
                    error_code="EXECUTION_TIMEOUT",
                    error_message=f"Gradle sandbox timed out after {eff_timeout}s",
                )
