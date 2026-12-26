"""
Tests for UniBus Priority Event Queue.
"""

import pytest
from pathlib import Path
from unibus.bus import UniBus
from unibus.models import EventPriority, EventStatus


@pytest.fixture
def bus(tmp_path: Path) -> UniBus:
    db_file = tmp_path / "test_unibus.db"
    return UniBus(db_path=db_file)


def test_event_priority_ordering(bus: UniBus):
    bus.publish_event("log.info", {"msg": "normal 1"}, priority=EventPriority.NORMAL)
    bus.publish_event("security.alert", {"msg": "critical leak"}, priority=EventPriority.CRITICAL)
    bus.publish_event("perf.warning", {"msg": "high latency"}, priority=EventPriority.HIGH)
    bus.publish_event("debug.trace", {"msg": "low trace"}, priority=EventPriority.LOW)

    polled = bus.poll_events(limit=10)
    assert len(polled) == 4
    priorities = [e.priority for e in polled]
    assert priorities == [
        EventPriority.CRITICAL,
        EventPriority.HIGH,
        EventPriority.NORMAL,
        EventPriority.LOW
    ]


def test_topic_wildcard_filtering(bus: UniBus):
    bus.publish_event("system.cpu.alert", {"load": 99})
    bus.publish_event("system.memory.alert", {"free_mb": 12})
    bus.publish_event("user.login", {"user": "admin"})

    system_events = bus.poll_events(topic="system.*")
    assert len(system_events) == 2
    for e in system_events:
        assert e.topic.startswith("system.")

    exact_events = bus.poll_events(topic="user.login")
    assert len(exact_events) == 1
    assert exact_events[0].topic == "user.login"


def test_claim_and_resolve_lifecycle(bus: UniBus):
    evt = bus.publish_event("task.ready", {"task_id": "t100"})
    assert evt.status == EventStatus.PENDING

    claimed = bus.claim_event(evt.event_id, "worker_prime")
    assert claimed is True

    claimed2 = bus.claim_event(evt.event_id, "worker_beta")
    assert claimed2 is False

    pending = bus.poll_events()
    assert len(pending) == 0

    resolved = bus.resolve_event(evt.event_id)
    assert resolved is True

    claimed_events = bus.poll_events(status=EventStatus.CLAIMED)
    assert len(claimed_events) == 0


def test_oversized_event_payload_rejected(bus: UniBus):
    huge_payload = {"blob": "x" * 1_100_000}
    with pytest.raises(ValueError, match="MAX_EVENT_BYTES"):
        bus.publish_event("system.overflow", huge_payload)


def test_claim_next_event_nack_expire_and_purge(bus: UniBus):
    bus.publish_event("build.low", {"id": 1}, priority=EventPriority.LOW)
    bus.publish_event("build.crit", {"id": 2}, priority=EventPriority.CRITICAL)

    # Atomic pop-and-claim picks CRITICAL first
    claimed = bus.claim_next_event("worker_1", topic="build.*")
    assert claimed is not None
    assert claimed.priority == EventPriority.CRITICAL
    assert claimed.claimed_by == "worker_1"

    # Wrong owner cannot nack; right owner requeues to PENDING
    assert bus.nack_event(claimed.event_id, agent_name="wrong_worker") is False
    assert bus.nack_event(claimed.event_id, agent_name="worker_1") is True

    # Re-claim & resolve, then expire remaining pending and purge all
    reclaimed = bus.claim_next_event("worker_2", topic="build.crit")
    assert reclaimed is not None and reclaimed.event_id == claimed.event_id
    assert bus.resolve_event(reclaimed.event_id) is True

    expired_count = bus.expire_old_events(ttl_seconds=0)
    assert expired_count == 1

    purged_count = bus.purge_resolved_events(older_than_seconds=0)
    assert purged_count == 2


