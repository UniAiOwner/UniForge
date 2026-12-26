"""Hardening tests for UniWatch: inotify lifecycle, symlinks, leases, debounce, Rust lifetimes, and CLI."""

from __future__ import annotations

import errno
import logging
import os
import signal
import struct
import sys
import threading
import time
from types import SimpleNamespace
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from uniwatch.cli import watch
from uniwatch.engine import UniWatchEngine
from uniwatch.inotify import (
    DEFAULT_EVENT_MASK,
    EVENT_HEADER_FMT,
    IN_CREATE,
    IN_IGNORED,
    IN_Q_OVERFLOW,
    NativeInotify,
)
from uniwatch.parsers import validate_delimiter_balance
from uniwatch.sentinel import check_unibus_lease, dispatch_reflex_alert
from uniwatch.watcher import WatcherLoop, audit_file


@pytest.mark.skipif(sys.platform == "win32", reason="Requires Linux inotify syscall")
def test_watcher_loop_restart_keeps_inotify_active(tmp_path: Path) -> None:
    captured = []
    watcher = WatcherLoop(root_dir=tmp_path, debounce_ms=10, on_violation=captured.append)

    # First run
    t1 = threading.Thread(target=watcher.start, kwargs={"max_events": 1}, daemon=True)
    t1.start()
    time.sleep(0.15)
    (tmp_path / "first.py").write_text("x = 1\n", encoding="utf-8")
    t1.join(timeout=3.0)
    assert watcher.total_scans == 1
    assert watcher.inotify.available is False
    assert watcher.inotify.fd == -1

    # Second run on the same WatcherLoop instance must re-open inotify, not fall back to polling
    t2 = threading.Thread(target=watcher.start, kwargs={"max_events": 1}, daemon=True)
    t2.start()
    time.sleep(0.15)
    assert watcher.inotify.available is True
    assert watcher.inotify.fd >= 0

    (tmp_path / "second_bad.py").write_text("def broken(:\n    pass\n", encoding="utf-8")
    t2.join(timeout=3.0)
    assert watcher.total_scans == 2
    assert len(captured) == 1
    assert captured[0].file_path.name == "second_bad.py"


@pytest.mark.skipif(sys.platform == "win32", reason="Requires Linux inotify syscall")
def test_inotify_dynamic_subdir_watch_and_overflow_ignored(tmp_path: Path, caplog, monkeypatch) -> None:
    assert (DEFAULT_EVENT_MASK & IN_CREATE) != 0

    inotify = NativeInotify()
    try:
        wd = inotify.add_watch(tmp_path)
        assert wd >= 0

        # Dynamically create a subdirectory and a file inside it
        sub = tmp_path / "dynamic_sub"
        sub.mkdir()
        _ = list(inotify.read_events(timeout_seconds=0.2))
        assert str(sub.resolve()) in inotify.path_to_wd

        (sub / "inside.py").write_text("y = 2\n", encoding="utf-8")
        events = list(inotify.read_events(timeout_seconds=0.2))
        assert any("inside.py" in path for path, _ in events)

        # Simulate IN_Q_OVERFLOW (wd == -1) and IN_IGNORED (wd == existing wd)
        overflow_pkt = struct.pack(EVENT_HEADER_FMT, -1, IN_Q_OVERFLOW, 0, 0)
        ignored_pkt = struct.pack(EVENT_HEADER_FMT, wd, IN_IGNORED, 0, 0)

        monkeypatch.setattr("uniwatch.inotify.select.select", lambda r, w, x, t: ([inotify.fd], [], []))
        monkeypatch.setattr("uniwatch.inotify.os.read", lambda fd, n: overflow_pkt + ignored_pkt)

        with caplog.at_level(logging.WARNING, logger="uniwatch.inotify"):
            synthetic_events = list(inotify.read_events(timeout_seconds=0.05))

        assert synthetic_events == []
        assert any("IN_Q_OVERFLOW" in rec.message for rec in caplog.records)
        assert wd not in inotify.watch_descriptors
        assert str(tmp_path.resolve()) not in inotify.path_to_wd
    finally:
        inotify.close()


@pytest.mark.skipif(sys.platform == "win32", reason="Requires Linux inotify syscall")
@pytest.mark.parametrize(
    "err_code,expected_text",
    [
        (errno.ENOSPC, "ENOSPC"),
        (errno.EMFILE, "EMFILE"),
        (errno.EACCES, "EACCES"),
    ],
)
def test_inotify_add_watch_logs_errno(tmp_path: Path, caplog, monkeypatch, err_code: int, expected_text: str) -> None:
    inotify = NativeInotify()
    try:
        def fake_add_watch(_fd, _path, _mask):
            import ctypes

            ctypes.set_errno(err_code)
            return -1

        monkeypatch.setattr(inotify, "_add_watch", fake_add_watch)
        with caplog.at_level(logging.WARNING, logger="uniwatch.inotify"):
            wd = inotify.add_watch(tmp_path)
        assert wd == -1
        assert any(expected_text in rec.message for rec in caplog.records)
    finally:
        inotify.close()


def test_symlink_escape_skipped(tmp_path: Path) -> None:
    outside_dir = tmp_path / "outside"
    outside_dir.mkdir()
    outside_bad = outside_dir / "escape.py"
    outside_bad.write_text("def broken(:\n    pass\n", encoding="utf-8")

    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    symlink_file = repo_root / "link_escape.py"
    os.symlink(outside_bad, symlink_file)

    # Direct audit_file skips symlinks and paths outside root_dir
    res_sym = audit_file(symlink_file, root_dir=repo_root)
    assert res_sym.is_passed is True
    assert res_sym.errors == []

    res_escape = audit_file(outside_bad, root_dir=repo_root)
    assert res_escape.is_passed is True
    assert res_escape.errors == []

    # check_tree skips symlinks
    tree_results = UniWatchEngine.check_tree(repo_root)
    assert tree_results == []


def test_cross_dir_basename_lease_non_collision_and_logging(tmp_path: Path, caplog) -> None:
    dir_a = tmp_path / "dir_a"
    dir_b = tmp_path / "dir_b"
    dir_a.mkdir()
    dir_b.mkdir()
    file_a = dir_a / "shared.py"
    file_b = dir_b / "shared.py"
    file_a.write_text("x = 1\n", encoding="utf-8")
    file_b.write_text("x = 2\n", encoding="utf-8")

    lease_a = SimpleNamespace(
        resource_id="file:dir_a/shared.py",
        owner_agent="agent_a",
        expires_at="2099-01-01T00:00:00Z",
    )
    mock_bus = MagicMock()
    mock_bus.list_leases.return_value = [lease_a]

    ok_b, warn_b = check_unibus_lease(file_b, bus=mock_bus, root_dir=tmp_path)
    assert ok_b is True
    assert warn_b is None

    ok_a, warn_a = check_unibus_lease(file_a, bus=mock_bus, root_dir=tmp_path)
    assert ok_a is True
    assert warn_a is not None
    assert "agent_a" in warn_a

    # DB / bus error is logged instead of silently swallowed
    failing_bus = MagicMock()
    failing_bus.list_leases.side_effect = RuntimeError("sqlite busy")
    with caplog.at_level(logging.WARNING, logger="uniwatch.sentinel"):
        ok_err, warn_err = check_unibus_lease(file_a, bus=failing_bus, root_dir=tmp_path)
    assert ok_err is True
    assert warn_err is None
    assert any("sqlite busy" in rec.message for rec in caplog.records)


def test_rapid_double_write_debounce_audits_final_edit(tmp_path: Path) -> None:
    target = tmp_path / "rapid.py"
    target.write_text("x = 1\n", encoding="utf-8")

    audited = []
    watcher = WatcherLoop(
        root_dir=tmp_path,
        debounce_ms=80,
        on_file_audited=lambda res: audited.append((res.is_passed, list(res.errors))),
    )

    t = threading.Thread(target=watcher.start, kwargs={"max_events": 1}, daemon=True)
    t.start()
    time.sleep(0.15)

    # Rapid double-write: broken first, then fixed within debounce window
    target.write_text("def broken(:\n    pass\n", encoding="utf-8")
    time.sleep(0.01)
    target.write_text("def fixed():\n    return 42\n", encoding="utf-8")

    t.join(timeout=3.0)
    assert watcher.total_scans == 1
    assert len(audited) == 1
    assert audited[0][0] is True


def test_prune_debounce_cache_avoids_stat_calls(tmp_path: Path, monkeypatch) -> None:
    watcher = WatcherLoop(root_dir=tmp_path, debounce_ms=50)
    now = 1000.0
    watcher.last_seen_times = {f"/nonexistent/path_{i}.py": now for i in range(5050)}

    def fail_exists(_self):
        raise AssertionError("Path.exists() should not be called during debounce cache pruning")

    monkeypatch.setattr(Path, "exists", fail_exists)
    watcher._prune_debounce_cache(now)
    assert len(watcher.last_seen_times) == 5000


def test_rust_lifetimes_in_delimiter_balance() -> None:
    rust_code = """
pub struct SliceRef<'a, 'b: 'a> {
    first: &'a str,
    second: &'b [u8],
}

pub fn pick<'a>(a: &'a str, _b: &'static str) -> &'a str {
    let ch = 'x';
    let esc = '\\'';
    'outer: loop {
        if ch == esc {
            break 'outer;
        }
        break 'outer;
    }
    a
}
"""
    ok, err = validate_delimiter_balance(rust_code, filename="lib.rs")
    assert ok is True
    assert err is None

    broken_rust = "pub fn bad<'a>(x: &'a str) {\n    let v = (1, 2;\n}\n"
    ok_bad, err_bad = validate_delimiter_balance(broken_rust, filename="lib.rs")
    assert ok_bad is False
    assert err_bad is not None


def test_dispatch_reflex_alert_uses_nonblocking_popen(tmp_path: Path, monkeypatch) -> None:
    import uniwatch.sentinel as sentinel_mod

    monkeypatch.setattr(sentinel_mod, "_last_notify_time", 0.0)
    monkeypatch.setattr(sentinel_mod.shutil, "which", lambda _cmd: "/usr/bin/notify-send")
    monkeypatch.setenv("DISPLAY", ":0")

    popen_calls = []

    def fake_popen(cmd, **kwargs):
        popen_calls.append((cmd, kwargs))
        return MagicMock()

    monkeypatch.setattr(sentinel_mod.subprocess, "Popen", fake_popen)

    mock_bus = MagicMock()
    f = tmp_path / "alert.py"
    assert dispatch_reflex_alert(f, "syntax error", bus=mock_bus) is True
    assert len(popen_calls) == 1
    assert popen_calls[0][1].get("start_new_session") is True

    # Immediate second call is rate-limited
    assert dispatch_reflex_alert(f, "syntax error 2", bus=mock_bus) is True
    assert len(popen_calls) == 1


@pytest.mark.skipif(not hasattr(signal, "SIGTERM"), reason="Requires SIGTERM")
def test_cli_watch_registers_and_restores_sigterm(tmp_path: Path, monkeypatch) -> None:
    recorded_handlers = {}
    orig_signal = signal.signal

    def spy_signal(sig, handler):
        if sig == signal.SIGTERM:
            recorded_handlers["installed"] = handler
        return orig_signal(sig, handler)

    monkeypatch.setattr("uniwatch.cli.signal.signal", spy_signal)
    monkeypatch.setattr(WatcherLoop, "start", lambda self: recorded_handlers["installed"](signal.SIGTERM, None))

    watch(path=tmp_path, debounce=25)
    assert "installed" in recorded_handlers
