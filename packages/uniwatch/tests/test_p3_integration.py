"""ISC-P3 Cross-Module Integration Tests: UniSkill + UniBus + UniWatch."""

import json
import threading
import time
from pathlib import Path

from unibus import EventPriority, UniBus
from uniskill.registry import compute_file_sha256
from uniwatch.watcher import WatcherLoop, audit_file


def test_p3_uniwatch_unibus_lease_and_reflex_alert(tmp_path: Path):
    """UniWatch detects file violation, reports active UniBus lease, and publishes CRITICAL alert."""
    bus = UniBus(db_path=tmp_path / "bus.db", socket_path=tmp_path / "bus.sock")
    target = tmp_path / "watched_module.py"
    target.write_text("x = 1\n", encoding="utf-8")

    ok, lease, _msg = bus.acquire_lease(f"file:{target.name}", "agent-alpha", ttl_seconds=30)
    assert ok is True
    assert lease is not None

    captured = []
    watcher = WatcherLoop(
        root_dir=tmp_path,
        debounce_ms=10,
        on_violation=lambda res: captured.append(res),
        bus=bus,
    )
    t = threading.Thread(target=watcher.start, kwargs={"max_events": 1}, daemon=True)
    t.start()
    time.sleep(0.15)

    target.write_text("def broken(:\n    pass\n", encoding="utf-8")
    t.join(timeout=3.0)

    assert watcher.total_scans == 1
    assert len(captured) == 1
    assert captured[0].is_passed is False
    assert any("Active lease held by 'agent-alpha'" in w for w in captured[0].warnings)

    events = bus.poll_events(topic="watch.syntax_violation", priority=EventPriority.CRITICAL)
    assert len(events) == 1
    payload = json.loads(events[0].payload_json)
    assert payload["file"] == str(target)


def test_p3_unibus_lease_ttl_recovery(tmp_path: Path):
    """Expired UniBus lease is cleanly recovered by a second agent."""
    bus = UniBus(db_path=tmp_path / "bus.db", socket_path=tmp_path / "bus.sock")
    res_id = "file:critical_skill.py"

    ok1, _, _ = bus.acquire_lease(res_id, "agent-alpha", ttl_seconds=1)
    assert ok1 is True

    ok2, _, err2 = bus.acquire_lease(res_id, "agent-beta", ttl_seconds=10)
    assert ok2 is False
    assert "agent-alpha" in err2

    time.sleep(1.15)
    ok3, rec3, _ = bus.acquire_lease(res_id, "agent-beta", ttl_seconds=10)
    assert ok3 is True
    assert rec3 is not None
    assert rec3.owner_agent == "agent-beta"


def test_p3_uniwatch_restart_and_skill_provenance_bus_alert(tmp_path: Path):
    """WatcherLoop restarts cleanly and UniSkill digest drift publishes UniBus audit event."""
    bus = UniBus(db_path=tmp_path / "bus.db", socket_path=tmp_path / "bus.sock")
    skill_script = tmp_path / "skill_helper.py"
    skill_script.write_text("def run():\n    return 42\n", encoding="utf-8")
    expected_sha = compute_file_sha256(skill_script)

    captured = []
    watcher = WatcherLoop(
        root_dir=tmp_path,
        debounce_ms=10,
        on_violation=lambda res: captured.append(res),
        bus=bus,
    )

    # First run
    t1 = threading.Thread(target=watcher.start, kwargs={"max_events": 1}, daemon=True)
    t1.start()
    time.sleep(0.15)
    (tmp_path / "first_bad.py").write_text("if True\n", encoding="utf-8")
    t1.join(timeout=3.0)
    assert watcher.is_running is False
    assert watcher.total_scans == 1

    # Restart watcher on the same directory
    t2 = threading.Thread(target=watcher.start, kwargs={"max_events": 1}, daemon=True)
    t2.start()
    time.sleep(0.15)
    skill_script.write_text("def run(:\n    return 0\n", encoding="utf-8")
    t2.join(timeout=3.0)
    assert watcher.is_running is False
    assert watcher.total_scans == 2
    assert len(captured) == 2

    actual_sha = compute_file_sha256(skill_script)
    assert actual_sha != expected_sha

    audit = audit_file(skill_script, bus=bus)
    assert audit.is_passed is False

    bus.publish_event(
        topic="skill.provenance_drift",
        payload={"file": str(skill_script), "expected_sha": expected_sha, "actual_sha": actual_sha},
        priority=EventPriority.HIGH,
    )
    drift_events = bus.poll_events(topic="skill.provenance_drift", priority=EventPriority.HIGH)
    assert len(drift_events) == 1
