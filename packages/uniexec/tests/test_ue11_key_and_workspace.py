"""UE-SCC 1.1 (UE11-T11) Tests: Atomic Signing Key, Cross-Process Quota & FIFO Rejection."""
from __future__ import annotations

import multiprocessing
import os
import sys
from pathlib import Path

import pytest

from uniexec.io_gateway import WorkspaceIOError, WorkspaceIOGateway
from uniexec.runtime import _load_or_create_signing_key


def _mp_init_key(key_path_str: str, q: multiprocessing.Queue) -> None:
    key = _load_or_create_signing_key(Path(key_path_str))
    q.put(key)


def _mp_write_quota(ws_str: str, idx: int, q: multiprocessing.Queue) -> None:
    gw = WorkspaceIOGateway(ws_str, max_file_bytes=600, max_total_bytes=1000)
    try:
        gw.write_text(f"mp_{idx}.txt", "z" * 450)
        q.put("ok")
    except WorkspaceIOError:
        q.put("blocked")


def _ensure_repo_pythonpath(monkeypatch: pytest.MonkeyPatch) -> None:
    repo_root = str(Path(__file__).resolve().parents[3])
    monkeypatch.syspath_prepend(repo_root)
    existing = os.environ.get("PYTHONPATH", "")
    parts = [p for p in existing.split(os.pathsep) if p]
    if repo_root not in parts:
        monkeypatch.setenv("PYTHONPATH", os.pathsep.join([repo_root, *parts]) if parts else repo_root)


def test_adv11_08_multiprocess_signing_key_converges(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _ensure_repo_pythonpath(monkeypatch)
    key_path = tmp_path / "signing.key"
    ctx = multiprocessing.get_context("spawn")
    q: multiprocessing.Queue = ctx.Queue()
    procs = [ctx.Process(target=_mp_init_key, args=(str(key_path), q)) for _ in range(6)]
    for p in procs:
        p.start()
    for p in procs:
        p.join(timeout=10.0)
        assert p.exitcode == 0

    keys = [q.get(timeout=2.0) for _ in range(6)]
    assert len(set(keys)) == 1
    assert len(keys[0]) == 32
    assert (os.stat(key_path).st_mode & 0o777) == 0o600


def test_adv11_09_invalid_existing_keys_fail_closed(tmp_path: Path) -> None:
    short_key = tmp_path / "short.key"
    short_key.write_bytes(b"too-short")
    os.chmod(short_key, 0o600)
    with pytest.raises(ValueError, match="at least 32 bytes"):
        _load_or_create_signing_key(short_key)

    bad_perm = tmp_path / "badperm.key"
    bad_perm.write_bytes(b"x" * 32)
    os.chmod(bad_perm, 0o644)
    with pytest.raises(ValueError, match="permissions"):
        _load_or_create_signing_key(bad_perm)

    link_key = tmp_path / "link.key"
    target = tmp_path / "real.key"
    target.write_bytes(b"y" * 32)
    link_key.symlink_to(target)
    with pytest.raises(ValueError, match="symlink"):
        _load_or_create_signing_key(link_key)


def test_adv11_10_cross_gateway_and_multiprocess_quota_enforced(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _ensure_repo_pythonpath(monkeypatch)
    ws = tmp_path / "ws"
    ws.mkdir()
    gw1 = WorkspaceIOGateway(ws, max_file_bytes=600, max_total_bytes=1000)
    gw2 = WorkspaceIOGateway(ws, max_file_bytes=600, max_total_bytes=1000)
    gw1.write_text("a.txt", "a" * 450)
    gw2.write_text("b.txt", "b" * 450)
    with pytest.raises(WorkspaceIOError, match="quota"):
        gw1.write_text("c.txt", "c" * 200)

    ws_mp = tmp_path / "ws_mp"
    ws_mp.mkdir()
    ctx = multiprocessing.get_context("spawn")
    q: multiprocessing.Queue = ctx.Queue()
    procs = [ctx.Process(target=_mp_write_quota, args=(str(ws_mp), i, q)) for i in range(5)]
    for p in procs:
        p.start()
    for p in procs:
        p.join(timeout=10.0)
        assert p.exitcode == 0

    results = [q.get(timeout=2.0) for _ in range(5)]
    assert results.count("ok") == 2
    assert results.count("blocked") == 3
    total = sum(p.stat().st_size for p in ws_mp.iterdir() if p.is_file() and p.name != ".uniexec-quota.lock")
    assert total == 900


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX FIFO test")
def test_adv11_11_read_text_rejects_fifo_without_blocking(tmp_path: Path) -> None:
    ws = tmp_path / "ws"
    ws.mkdir()
    fifo_path = ws / "pipe.fifo"
    os.mkfifo(fifo_path)

    gw = WorkspaceIOGateway(ws)
    with pytest.raises(WorkspaceIOError, match="regular files"):
        gw.read_text("pipe.fifo")


def test_ue_workspace_idempotent_retry_and_audit_checkpoint_recovery(tmp_path: Path) -> None:
    from uniexec.models import ExecutionRequest
    from uniexec.policy import PolicyContext
    from uniexec.runtime import build_default_compat_engine

    state_dir = tmp_path / "state"
    ws = tmp_path / "ws"
    ws.mkdir()

    gw = WorkspaceIOGateway(ws, max_file_bytes=600, max_total_bytes=800)
    r1 = gw.write_text("sub/file.txt", "a" * 500)
    r2 = gw.write_text("sub/file.txt", "a" * 500)
    assert r1 == r2 == {"path": "sub/file.txt", "bytes_written": 500}
    assert gw.read_text("sub/file.txt") == "a" * 500
    assert gw.delete_file("sub/file.txt") == {"path": "sub/file.txt", "deleted": True}
    # Quota is reclaimed after delete, allowing another write of the same size
    assert gw.write_text("sub/file2.txt", "b" * 500)["bytes_written"] == 500

    # Engine recovery across restart verifies audit.checkpoint against audit.db
    engine1 = build_default_compat_engine(state_dir=state_dir, workspace_root=ws)
    res1 = engine1.engine.execute(
        ExecutionRequest(task_id="T-REC", actor_id="agent-1", source="print(1)"),
        PolicyContext(actor_id="agent-1", task_id="T-REC"),
    )
    assert res1.error_code in {"NO_VERIFIED_BACKEND", "BACKEND_ERROR"}

    engine2 = build_default_compat_engine(state_dir=state_dir, workspace_root=ws)
    res2 = engine2.engine.execute(
        ExecutionRequest(task_id="T-REC", actor_id="agent-1", source="print(1)"),
        PolicyContext(actor_id="agent-1", task_id="T-REC"),
    )
    assert res2.error_code in {"NO_VERIFIED_BACKEND", "BACKEND_ERROR"}
    assert engine2.engine.audit_sink.verify_chain() is True
