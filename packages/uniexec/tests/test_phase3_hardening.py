"""Phase 3 hardening tests: WorkspaceIOGateway dir_fd pinning (DEF-09) & adapter arg bounds (DEF-08)."""
from __future__ import annotations

import math
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from uniexec.adapters import (
    _default_bus_acquire_lease,
    _default_bus_publish_event,
    _default_memory_recall,
    _default_memory_store_fact,
    _default_query_research_papers,
)
from uniexec.io_gateway import WorkspaceIOError, WorkspaceIOGateway


def test_io_gateway_dir_fd_nested_write_read_delete(tmp_path: Path) -> None:
    gw = WorkspaceIOGateway(tmp_path)
    res = gw.write_text("nested/sub/hello.txt", "phase3-ok")
    assert res["path"] == "nested/sub/hello.txt"
    assert res["bytes_written"] == 9
    assert gw.read_text("nested/sub/hello.txt") == "phase3-ok"
    del_res = gw.delete_file("nested/sub/hello.txt")
    assert del_res["deleted"] is True


def test_io_gateway_rejects_symlink_parent_and_target(tmp_path: Path) -> None:
    outside = tmp_path.parent / "outside_target"
    outside.mkdir(exist_ok=True)
    ws = tmp_path / "ws"
    ws.mkdir()
    (ws / "link_dir").symlink_to(outside)

    gw = WorkspaceIOGateway(ws)
    with pytest.raises(WorkspaceIOError):
        gw.write_text("link_dir/pwn.txt", "nope")

    real_file = outside / "secret.txt"
    real_file.write_text("secret", encoding="utf-8")
    (ws / "link_file.txt").symlink_to(real_file)
    with pytest.raises(WorkspaceIOError):
        gw.write_text("link_file.txt", "overwrite")
    with pytest.raises(WorkspaceIOError):
        gw.delete_file("link_file.txt")


def test_io_gateway_concurrent_writes_safe(tmp_path: Path) -> None:
    gw = WorkspaceIOGateway(tmp_path)

    def _worker(idx: int) -> str:
        rel = f"concurrent/dir_{idx % 4}/file_{idx}.txt"
        gw.write_text(rel, f"payload-{idx}")
        return gw.read_text(rel)

    with ThreadPoolExecutor(max_workers=6) as pool:
        results = list(pool.map(_worker, range(24)))
    assert results == [f"payload-{i}" for i in range(24)]


@pytest.mark.parametrize(
    "bad_args",
    [
        {"query": ""},
        {"query": "   "},
        {"query": "ok", "top_k": 0},
        {"query": "ok", "top_k": 101},
        {"query": "ok", "top_k": True},
        {"query": "ok", "top_k": "5"},
    ],
)
def test_adapter_memory_recall_rejects_out_of_bounds(bad_args: dict) -> None:
    with pytest.raises((ValueError, TypeError)):
        _default_memory_recall(bad_args)


@pytest.mark.parametrize(
    "bad_args",
    [
        {"subject": "", "predicate": "is", "target_object": "ok"},
        {"subject": "a", "predicate": "is", "target_object": "b", "confidence": -0.01},
        {"subject": "a", "predicate": "is", "target_object": "b", "confidence": 1.01},
        {"subject": "a", "predicate": "is", "target_object": "b", "confidence": math.nan},
        {"subject": "a", "predicate": "is", "target_object": "b", "confidence": True},
    ],
)
def test_adapter_memory_store_fact_rejects_out_of_bounds(bad_args: dict) -> None:
    with pytest.raises((ValueError, TypeError)):
        _default_memory_store_fact(bad_args)


@pytest.mark.parametrize(
    "bad_args",
    [
        {"resource_id": ""},
        {"resource_id": "file.py", "ttl_seconds": 0},
        {"resource_id": "file.py", "ttl_seconds": 86_401},
        {"resource_id": "file.py", "ttl_seconds": False},
    ],
)
def test_adapter_acquire_lease_rejects_out_of_bounds(bad_args: dict) -> None:
    with pytest.raises((ValueError, TypeError)):
        _default_bus_acquire_lease(bad_args)


@pytest.mark.parametrize(
    "bad_args",
    [
        {"topic": "", "payload": {}},
        {"topic": "x", "payload": "not-a-dict"},
        {"topic": "x", "payload": {}, "priority": "INVALID_PRIORITY"},
    ],
)
def test_adapter_publish_event_rejects_invalid_args(bad_args: dict) -> None:
    with pytest.raises((ValueError, TypeError)):
        _default_bus_publish_event(bad_args)


def test_adapter_query_research_papers_rejects_bad_top_k() -> None:
    with pytest.raises(ValueError):
        _default_query_research_papers({"query": "vsa", "top_k": 500})
