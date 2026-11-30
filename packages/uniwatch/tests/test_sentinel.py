"""
Tests for UniWatch Sentinel Bridge (Law-000, Leases, Drift).
"""

from pathlib import Path
from uniwatch.sentinel import (
    check_univerify_invariants,
    check_unibus_lease,
)


def test_invariant_suppress_rejection():
    code = """
@Suppress("UNCHECKED_CAST")
fun castValue(x: Any): String = x as String
"""
    ok, violations = check_univerify_invariants(code, Path("Service.kt"))
    assert ok is False
    assert any("Suppress" in v or "LAW-000" in v for v in violations)


def test_clean_code_invariants():
    code = """
package com.uniai.core
fun cleanValue(x: String): String = x.trim()
"""
    ok, violations = check_univerify_invariants(code, Path("Service.kt"))
    assert ok is True
    assert len(violations) == 0


def test_unibus_lease_check_integration():
    ok, warn = check_unibus_lease(Path("clean_file.py"))
    assert ok is True


def test_univerify_bridge_catches_unsafe_exec_and_type_ignore(tmp_path: Path):
    from uniwatch.engine import UniWatchEngine

    ok, violations = check_univerify_invariants("x = eval('1+1')\n", Path("unsafe.py"))
    assert ok is False
    assert any("UNSAFE-DYNAMIC-EXEC" in v for v in violations)

    # Verify check_tree ignores node_modules even inside a dot-prefixed parent directory
    root = tmp_path / ".hidden_parent" / "repo"
    ignored = root / "node_modules" / "pkg"
    ignored.mkdir(parents=True)
    (ignored / "bad.py").write_text("eval('1')\n", encoding="utf-8")

    src = root / "src"
    src.mkdir(parents=True)
    (src / "good.py").write_text("x = 1\n", encoding="utf-8")

    results = UniWatchEngine.check_tree(root)
    assert len(results) == 0


def test_watcher_loop_cross_platform_detection(tmp_path: Path):
    import threading
    import time
    from uniwatch.watcher import WatcherLoop

    captured = []
    watcher = WatcherLoop(root_dir=tmp_path, debounce_ms=10, on_violation=lambda r: captured.append(r))
    t = threading.Thread(target=watcher.start, kwargs={"max_events": 1}, daemon=True)
    t.start()
    time.sleep(0.2)

    bad_file = tmp_path / "broken.py"
    bad_file.write_text("def broken(:\n    pass\n", encoding="utf-8")
    t.join(timeout=3.0)

    assert watcher.total_scans == 1
    assert len(captured) == 1
    assert captured[0].is_passed is False


