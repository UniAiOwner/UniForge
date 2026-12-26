from __future__ import annotations

import errno
import os
from pathlib import Path

import pytest

from uniexec.platforms.cgroups import (
    CgroupV2Config,
    CgroupV2Lease,
    CgroupV2Manager,
    CgroupV2Unavailable,
)


def config(parent: Path) -> CgroupV2Config:
    return CgroupV2Config(parent=str(parent), memory_max_bytes=128 * 1024 * 1024)


def test_config_rejects_relative_parent() -> None:
    with pytest.raises(ValueError, match="absolute"):
        CgroupV2Config(parent="relative/path", memory_max_bytes=1024)


def test_config_rejects_invalid_limits(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="cpu quota"):
        CgroupV2Config(
            parent=str(tmp_path),
            memory_max_bytes=1024,
            cpu_quota_us=200_000,
            cpu_period_us=100_000,
        )
    with pytest.raises(ValueError, match="pids_max"):
        CgroupV2Config(parent=str(tmp_path), memory_max_bytes=1024, pids_max=0)


def test_manager_fails_closed_when_parent_is_not_cgroup_v2(tmp_path: Path) -> None:
    with pytest.raises(CgroupV2Unavailable, match="cgroup v2 parent"):
        CgroupV2Manager(config(tmp_path)).create()


def test_manager_requires_all_workload_controllers(tmp_path: Path) -> None:
    (tmp_path / "cgroup.controllers").write_text("memory pids\n", encoding="ascii")
    (tmp_path / "cgroup.subtree_control").write_text("memory pids\n", encoding="ascii")
    with pytest.raises(CgroupV2Unavailable, match="cpu"):
        CgroupV2Manager(config(tmp_path)).create()


def test_manager_requires_controllers_enabled_for_children(tmp_path: Path) -> None:
    (tmp_path / "cgroup.controllers").write_text("cpu memory pids\n", encoding="ascii")
    (tmp_path / "cgroup.subtree_control").write_text("cpu memory\n", encoding="ascii")
    with pytest.raises(CgroupV2Unavailable, match="not enabled"):
        CgroupV2Manager(config(tmp_path)).create()


def test_lease_attaches_pid_and_issues_group_kill(tmp_path: Path) -> None:
    (tmp_path / "cgroup.procs").write_text("", encoding="ascii")
    (tmp_path / "cgroup.kill").write_text("", encoding="ascii")
    lease = CgroupV2Lease(tmp_path, cleanup_timeout_seconds=0.1)
    lease.attach(1234)
    lease.kill()
    assert (tmp_path / "cgroup.procs").read_text(encoding="ascii") == "1234\n"
    assert (tmp_path / "cgroup.kill").read_text(encoding="ascii") == "1\n"


def test_manager_applies_memory_cpu_pid_and_oom_group_limits(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    (tmp_path / "cgroup.controllers").write_text(
        "cpu memory pids\n", encoding="ascii"
    )
    (tmp_path / "cgroup.subtree_control").write_text(
        "cpu memory pids\n", encoding="ascii"
    )
    original_mkdir = Path.mkdir
    control_files = (
        "cgroup.procs",
        "cgroup.kill",
        "cgroup.events",
        "memory.max",
        "memory.swap.max",
        "memory.oom.group",
        "cpu.max",
        "pids.max",
    )

    def fake_mkdir(path: Path, *args: object, **kwargs: object) -> None:
        original_mkdir(path, *args, **kwargs)
        if path.parent == tmp_path and path.name.startswith("uniexec-"):
            for name in control_files:
                (path / name).touch()

    monkeypatch.setattr(Path, "mkdir", fake_mkdir)
    limits = CgroupV2Config(
        parent=str(tmp_path),
        memory_max_bytes=134_217_728,
        cpu_quota_us=25_000,
        cpu_period_us=100_000,
        pids_max=12,
    )
    lease = CgroupV2Manager(limits).create()
    assert (lease.path / "memory.max").read_text(encoding="ascii") == "134217728\n"
    assert (lease.path / "memory.swap.max").read_text(encoding="ascii") == "0\n"
    assert (lease.path / "memory.oom.group").read_text(encoding="ascii") == "1\n"
    assert (lease.path / "cpu.max").read_text(encoding="ascii") == "25000 100000\n"
    assert (lease.path / "pids.max").read_text(encoding="ascii") == "12\n"


def test_cgroup_manager_writes_io_max_when_configured(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    (tmp_path / "cgroup.controllers").write_text("cpu memory pids io\n", encoding="ascii")
    (tmp_path / "cgroup.subtree_control").write_text("cpu memory pids io\n", encoding="ascii")
    original_mkdir = Path.mkdir
    control_files = (
        "cgroup.procs",
        "cgroup.kill",
        "cgroup.events",
        "memory.max",
        "memory.swap.max",
        "memory.oom.group",
        "cpu.max",
        "pids.max",
        "io.max",
    )

    def fake_mkdir(path: Path, *args: object, **kwargs: object) -> None:
        original_mkdir(path, *args, **kwargs)
        if path.parent == tmp_path and path.name.startswith("uniexec-"):
            for name in control_files:
                (path / name).touch()

    monkeypatch.setattr(Path, "mkdir", fake_mkdir)
    limits = CgroupV2Config(
        parent=str(tmp_path),
        memory_max_bytes=128 * 1024 * 1024,
        io_device="8:0",
        io_rbps=10_485_760,
        io_wbps=5_242_880,
    )
    lease = CgroupV2Manager(limits).create()
    assert (lease.path / "io.max").read_text(encoding="ascii") == "8:0 rbps=10485760 wbps=5242880\n"


def test_cgroup_manager_fails_closed_when_io_controller_missing(tmp_path: Path) -> None:
    (tmp_path / "cgroup.controllers").write_text("cpu memory pids\n", encoding="ascii")
    (tmp_path / "cgroup.subtree_control").write_text("cpu memory pids\n", encoding="ascii")
    limits = CgroupV2Config(
        parent=str(tmp_path),
        memory_max_bytes=128 * 1024 * 1024,
        io_device="8:0",
        io_rbps=1024,
    )
    with pytest.raises(CgroupV2Unavailable, match="io"):
        CgroupV2Manager(limits).create()


def test_manager_scopes_cgroup_name_to_pid(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    (tmp_path / "cgroup.controllers").write_text("cpu memory pids\n", encoding="ascii")
    (tmp_path / "cgroup.subtree_control").write_text("cpu memory pids\n", encoding="ascii")
    original_mkdir = Path.mkdir
    control_files = (
        "cgroup.procs",
        "cgroup.kill",
        "cgroup.events",
        "memory.max",
        "memory.swap.max",
        "memory.oom.group",
        "cpu.max",
        "pids.max",
    )

    def fake_mkdir(path: Path, *args: object, **kwargs: object) -> None:
        original_mkdir(path, *args, **kwargs)
        if path.parent == tmp_path and path.name.startswith("uniexec-"):
            for name in control_files:
                (path / name).touch()

    monkeypatch.setattr(Path, "mkdir", fake_mkdir)
    lease = CgroupV2Manager(config(tmp_path)).create()
    assert lease.path.name.startswith(f"uniexec-{os.getpid()}-")


def test_lease_close_retries_transient_ebusy_on_rmdir(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    child = tmp_path / f"uniexec-{os.getpid()}-test"
    child.mkdir()
    (child / "cgroup.kill").write_text("", encoding="ascii")
    (child / "cgroup.events").write_text("populated 0\n", encoding="ascii")

    attempts = 0
    orig_rmdir = Path.rmdir

    def flaky_rmdir(path: Path) -> None:
        nonlocal attempts
        if path == child:
            attempts += 1
            if attempts < 3:
                raise OSError(errno.EBUSY, "Device or resource busy")
            for item in path.iterdir():
                item.unlink()
        orig_rmdir(path)

    monkeypatch.setattr(Path, "rmdir", flaky_rmdir)
    lease = CgroupV2Lease(child, cleanup_timeout_seconds=1.0)
    lease.close()
    assert attempts == 3
    assert not child.exists()
