from __future__ import annotations

from pathlib import Path

import pytest

from uniexec2.platforms.cgroups import (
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
