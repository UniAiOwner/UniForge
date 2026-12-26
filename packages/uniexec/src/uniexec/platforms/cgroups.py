"""Fail-closed cgroup v2 workload resource controller."""
from __future__ import annotations
import errno
import logging
import math
import os
import re
import time
import uuid
from dataclasses import dataclass
from pathlib import Path

logger = logging.getLogger(__name__)


class CgroupV2Unavailable(RuntimeError):
    """Raised when a delegated cgroup v2 subtree cannot enforce required limits."""


@dataclass(frozen=True, slots=True)
class CgroupV2Config:
    parent: str
    memory_max_bytes: int
    cpu_quota_us: int = 50_000
    cpu_period_us: int = 100_000
    pids_max: int = 32
    cleanup_timeout_seconds: float = 2.0
    io_device: str | None = None
    io_rbps: int | None = None
    io_wbps: int | None = None

    def __post_init__(self) -> None:
        if not self.parent or not Path(self.parent).is_absolute():
            raise ValueError("cgroup parent must be an explicit absolute path")
        for name in ("memory_max_bytes", "cpu_quota_us", "cpu_period_us", "pids_max"):
            if getattr(self, name) <= 0:
                raise ValueError(f"{name} must be positive")
        if self.cpu_quota_us > self.cpu_period_us:
            raise ValueError("cpu quota must not exceed the configured period")
        if (
            not math.isfinite(self.cleanup_timeout_seconds)
            or self.cleanup_timeout_seconds <= 0
        ):
            raise ValueError("cleanup timeout must be finite and positive")
        if self.io_device is not None:
            if not re.fullmatch(r"\d+:\d+", self.io_device):
                raise ValueError("io_device must be '<major>:<minor>'")
            if self.io_rbps is None and self.io_wbps is None:
                raise ValueError("io_rbps or io_wbps must be set when io_device is provided")
            for name in ("io_rbps", "io_wbps"):
                val = getattr(self, name)
                if val is not None and val <= 0:
                    raise ValueError(f"{name} must be positive")
        elif self.io_rbps is not None or self.io_wbps is not None:
            raise ValueError("io_device must be set when io_rbps or io_wbps is provided")


_REQUIRED_CONTROLLERS = frozenset({"cpu", "memory", "pids"})


class CgroupV2Lease:
    """One workload cgroup. The caller must close it on every exit path."""

    def __init__(self, path: Path, cleanup_timeout_seconds: float) -> None:
        self.path = path
        self.cleanup_timeout_seconds = cleanup_timeout_seconds
        self._closed = False

    def attach(self, pid: int) -> None:
        if self._closed or pid <= 0:
            raise CgroupV2Unavailable("invalid or closed cgroup lease")
        try:
            (self.path / "cgroup.procs").write_text(f"{pid}\n", encoding="ascii")
        except OSError as exc:
            raise CgroupV2Unavailable("failed to attach workload to cgroup") from exc

    def kill(self) -> None:
        if self._closed:
            return
        try:
            (self.path / "cgroup.kill").write_text("1\n", encoding="ascii")
        except OSError as exc:
            raise CgroupV2Unavailable("cgroup.kill could not terminate workload") from exc

    def close(self) -> None:
        if self._closed:
            return
        self.kill()
        deadline = time.monotonic() + self.cleanup_timeout_seconds
        events = self.path / "cgroup.events"
        while True:
            try:
                state = events.read_text(encoding="ascii")
            except OSError as exc:
                raise CgroupV2Unavailable("cannot inspect cgroup cleanup state") from exc
            if "populated 0" in state.splitlines():
                try:
                    self.path.rmdir()
                except OSError as exc:
                    if exc.errno == errno.EBUSY and time.monotonic() < deadline:
                        time.sleep(0.02)
                        continue
                    raise CgroupV2Unavailable("workload cgroup could not be removed") from exc
                self._closed = True
                return
            if time.monotonic() >= deadline:
                break
            time.sleep(0.02)
        raise CgroupV2Unavailable("workload processes remained after cgroup.kill")


class CgroupV2Manager:
    """Creates per-execution cgroups under an explicitly delegated parent."""

    def __init__(self, config: CgroupV2Config) -> None:
        self.config = config
        self.parent = Path(config.parent)

    def create(self) -> CgroupV2Lease:
        if not self.parent.is_dir():
            raise CgroupV2Unavailable("configured cgroup parent does not exist")
        controllers_file = self.parent / "cgroup.controllers"
        subtree_file = self.parent / "cgroup.subtree_control"
        try:
            available = set(controllers_file.read_text(encoding="ascii").split())
            enabled = set(subtree_file.read_text(encoding="ascii").split())
        except OSError as exc:
            raise CgroupV2Unavailable("configured path is not a usable cgroup v2 parent") from exc
        required_controllers = set(_REQUIRED_CONTROLLERS)
        if self.config.io_device is not None:
            required_controllers.add("io")
        missing = required_controllers - available
        if missing:
            raise CgroupV2Unavailable(
                f"required cgroup controllers unavailable: {', '.join(sorted(missing))}"
            )
        disabled = required_controllers - enabled
        if disabled:
            raise CgroupV2Unavailable(
                f"controllers are not enabled for delegated children: {', '.join(sorted(disabled))}"
            )

        child = self.parent / f"uniexec-{os.getpid()}-{uuid.uuid4().hex}"
        try:
            child.mkdir(mode=0o700)
            required_files = [
                "cgroup.procs",
                "cgroup.kill",
                "cgroup.events",
                "memory.max",
                "memory.swap.max",
                "memory.oom.group",
                "cpu.max",
                "pids.max",
            ]
            if self.config.io_device is not None:
                required_files.append("io.max")
            if any(not (child / name).exists() for name in required_files):
                raise CgroupV2Unavailable("cgroup v2 child lacks required control files")
            (child / "memory.max").write_text(
                f"{self.config.memory_max_bytes}\n", encoding="ascii"
            )
            (child / "memory.swap.max").write_text("0\n", encoding="ascii")
            (child / "memory.oom.group").write_text("1\n", encoding="ascii")
            (child / "cpu.max").write_text(
                f"{self.config.cpu_quota_us} {self.config.cpu_period_us}\n",
                encoding="ascii",
            )
            (child / "pids.max").write_text(f"{self.config.pids_max}\n", encoding="ascii")
            if self.config.io_device is not None:
                parts = [self.config.io_device]
                if self.config.io_rbps is not None:
                    parts.append(f"rbps={self.config.io_rbps}")
                if self.config.io_wbps is not None:
                    parts.append(f"wbps={self.config.io_wbps}")
                (child / "io.max").write_text(" ".join(parts) + "\n", encoding="ascii")
            return CgroupV2Lease(child, self.config.cleanup_timeout_seconds)
        except CgroupV2Unavailable:
            try:
                child.rmdir()
            except OSError as rm_exc:
                logger.debug("Ignoring cgroup rmdir cleanup failure for %s: %s", child, rm_exc)
            raise
        except OSError as exc:
            try:
                child.rmdir()
            except OSError as rm_exc:
                logger.debug("Ignoring cgroup rmdir cleanup failure for %s: %s", child, rm_exc)
            raise CgroupV2Unavailable("failed to configure workload cgroup limits") from exc
