"""
Hardening tests for UniBus: UDS permissions/payloads/slow-client broadcast,
UTC/naive timestamps, lease metadata/force-release/scope, SQL LIKE escaping,
nack dead-lettering, stale CLAIMED recovery, batched IN clauses, and WAL contention.
"""

import asyncio
import errno
import os
import stat
import threading
from contextlib import aclosing
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from unibus.bus import UniBus
from unibus.bus_events import _BusEventsMixin, _topic_to_like_pattern
from unibus.bus_leases import _BusLeasesMixin
from unibus.bus_mesh import _BusMeshMixin
from unibus.config import MAX_EVENT_BYTES
from unibus.models import (
    AgentHeartbeatRecord,
    EventPriority,
    EventStatus,
    WorkLeaseRecord,
)
from unibus.uds import UDSServer, is_uds_server_alive, publish_uds_sync, subscribe_uds_events


def test_uds_large_payload_and_0600_permissions(tmp_path: Path):
    async def _runner():
        sock_path = tmp_path / "hardened.sock"
        server = UDSServer(sock_path)
        await server.start()
        try:
            mode = stat.S_IMODE(os.lstat(sock_path).st_mode)
            assert mode == 0o600

            received = []

            async def _consume():
                async with aclosing(subscribe_uds_events(sock_path)) as stream:
                    async for pkt in stream:
                        received.append(pkt)
                        break

            consumer = asyncio.create_task(_consume())
            await asyncio.sleep(0.05)

            # > 64 KiB payload (200 KiB)
            big_blob = "A" * (200 * 1024)
            await server.broadcast({"topic": "large.payload", "blob": big_blob})

            await asyncio.wait_for(consumer, timeout=3.0)
            assert len(received) == 1
            assert received[0]["topic"] == "large.payload"
            assert len(received[0]["blob"]) == 200 * 1024
        finally:
            await server.stop()

    asyncio.run(_runner())


def test_uds_dangling_symlink_and_active_socket_protection(tmp_path: Path):
    async def _runner():
        sock_path = tmp_path / "symlink.sock"
        # Create a dangling symlink
        sock_path.symlink_to(tmp_path / "nonexistent_target")
        assert os.path.lexists(sock_path)
        assert not sock_path.exists()

        server1 = UDSServer(sock_path)
        await server1.start()
        try:
            assert is_uds_server_alive(sock_path) is True
            assert not sock_path.is_symlink()

            # Starting a second server on the active socket must fail without unlinking server1
            server2 = UDSServer(sock_path)
            with pytest.raises(OSError) as exc_info:
                await server2.start()
            assert exc_info.value.errno == errno.EADDRINUSE
            assert is_uds_server_alive(sock_path) is True
        finally:
            await server1.stop()

    asyncio.run(_runner())


def test_uds_slow_subscriber_does_not_stall_fast_subscribers(tmp_path: Path):
    async def _runner():
        sock_path = tmp_path / "slow_client.sock"
        server = UDSServer(sock_path)
        server.BROADCAST_DRAIN_TIMEOUT = 0.05
        await server.start()
        try:
            received = []

            async def _fast_consumer():
                async with aclosing(subscribe_uds_events(sock_path)) as stream:
                    async for pkt in stream:
                        received.append(pkt)
                        break

            fast_task = asyncio.create_task(_fast_consumer())
            await asyncio.sleep(0.05)

            # Inject a mock slow subscriber whose drain() blocks for 5 seconds
            slow_writer = MagicMock(spec=asyncio.StreamWriter)
            slow_writer.is_closing.return_value = False

            async def _stalled_drain():
                await asyncio.sleep(5.0)

            slow_writer.drain.side_effect = _stalled_drain
            server.subscribers.add(slow_writer)

            await asyncio.wait_for(
                server.broadcast({"topic": "fast.delivery", "ok": True}),
                timeout=0.5,
            )
            await asyncio.wait_for(fast_task, timeout=1.0)

            assert len(received) == 1
            assert received[0]["topic"] == "fast.delivery"
            assert slow_writer not in server.subscribers
            slow_writer.close.assert_called_once()
        finally:
            await server.stop()

    asyncio.run(_runner())


def test_uds_oversized_client_line_handled_gracefully(tmp_path: Path):
    import gc

    async def _runner():
        sock_path = tmp_path / "oversize.sock"
        server = UDSServer(sock_path)
        await server.start()
        try:
            reader, writer = await asyncio.open_unix_connection(str(sock_path), limit=MAX_EVENT_BYTES)
            try:
                # Send a line exceeding MAX_EVENT_BYTES without crashing server
                writer.write(b"x" * (MAX_EVENT_BYTES + 128) + b"\n")
                await writer.drain()
                await asyncio.sleep(0.05)
                assert is_uds_server_alive(sock_path) is True
                await asyncio.sleep(0.02)
            finally:
                writer.close()
                await writer.wait_closed()
                del reader, writer
        finally:
            await server.stop()
            del server
            await asyncio.sleep(0.02)
            gc.collect()

    asyncio.run(_runner())


def test_naive_utc_timestamps_consistent_across_models_and_bus(tmp_path: Path):
    bus = UniBus(db_path=tmp_path / "naive_ts.db")
    future_naive = (datetime.now(timezone.utc) + timedelta(seconds=120)).replace(tzinfo=None).isoformat()
    past_naive = (datetime.now(timezone.utc) - timedelta(seconds=120)).replace(tzinfo=None).isoformat()

    lease_future = WorkLeaseRecord(resource_id="r_fut", owner_agent="a", expires_at=future_naive)
    lease_past = WorkLeaseRecord(resource_id="r_past", owner_agent="a", expires_at=past_naive)
    assert lease_future.is_expired() is False
    assert lease_past.is_expired() is True

    hb_recent = AgentHeartbeatRecord(agent_name="ag1", last_seen=future_naive)
    hb_old = AgentHeartbeatRecord(agent_name="ag2", last_seen=past_naive)
    assert hb_recent.is_stale(threshold_seconds=60) is False
    assert hb_old.is_stale(threshold_seconds=60) is True

    # Insert a naive future lease into DB and verify acquire_lease blocks another owner & renew succeeds
    with bus.db.transaction() as conn:
        conn.execute(
            """
            INSERT INTO work_leases (resource_id, owner_agent, acquired_at, expires_at, ttl_seconds, scope, metadata_json)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            ("res:naive", "owner_1", past_naive, future_naive, 120, "worktree", "{}"),
        )

    ok_other, _, _ = bus.acquire_lease("res:naive", "owner_2", ttl_seconds=30)
    assert ok_other is False

    ok_renew, renewed, _ = bus.renew_lease("res:naive", "owner_1", ttl_seconds=60)
    assert ok_renew is True
    assert renewed is not None
    assert renewed.scope == "worktree"


def test_lease_metadata_preservation_and_force_release(tmp_path: Path):
    bus = UniBus(db_path=tmp_path / "lease_meta.db")
    ok, lease, _ = bus.acquire_lease(
        "res:meta",
        "agent_a",
        ttl_seconds=60,
        metadata={"branch": "feat/x", "priority": 1},
        scope="session",
    )
    assert ok is True
    assert lease is not None
    assert lease.scope == "session"

    # Re-acquire by same owner with metadata=None preserves existing metadata_json
    ok2, lease2, _ = bus.acquire_lease("res:meta", "agent_a", ttl_seconds=90, metadata=None, scope="session")
    assert ok2 is True
    assert lease2 is not None
    assert '"branch": "feat/x"' in lease2.metadata_json

    # Wrong owner cannot release without force=True
    assert bus.release_lease("res:meta", owner_agent="agent_b") is False
    # Force release succeeds even when owner_agent does not match
    assert bus.release_lease("res:meta", owner_agent="agent_b", force=True) is True


def test_topic_wildcard_sql_like_escaping(tmp_path: Path):
    bus = UniBus(db_path=tmp_path / "topic_escape.db")
    bus.publish_event("build_1.done", {"ok": True})
    bus.publish_event("buildX1.done", {"ok": True})
    bus.publish_event("100%.ready", {"ok": True})
    bus.publish_event("100abc.ready", {"ok": True})

    underscore_matches = bus.poll_events(topic="build_1.*")
    assert [e.topic for e in underscore_matches] == ["build_1.done"]

    percent_matches = bus.poll_events(topic="100%.*")
    assert [e.topic for e in percent_matches] == ["100%.ready"]

    claimed = bus.claim_next_event("worker_esc", topic="build_1.*")
    assert claimed is not None
    assert claimed.topic == "build_1.done"


def test_nack_event_dead_letter_and_stale_claimed_recovery(tmp_path: Path):
    bus = UniBus(db_path=tmp_path / "dlq.db")
    evt = bus.publish_event("poison.pill", {"bad": 1}, priority=EventPriority.HIGH, max_retries=2)

    # First claim & nack -> nack_count=1, back to PENDING
    assert bus.claim_event(evt.event_id, "w1") is True
    assert bus.nack_event(evt.event_id, agent_name="w1") is True
    pending = bus.poll_events(status=EventStatus.PENDING)
    assert len(pending) == 1
    assert pending[0].nack_count == 1

    # Second claim & nack -> nack_count=2 >= max_retries -> DEAD_LETTER
    assert bus.claim_event(evt.event_id, "w2") is True
    assert bus.nack_event(evt.event_id, agent_name="w2") is True
    assert bus.poll_events(status=EventStatus.PENDING) == []
    dlq = bus.poll_events(status=EventStatus.DEAD_LETTER)
    assert len(dlq) == 1
    assert dlq[0].event_id == evt.event_id
    assert dlq[0].nack_count == 2

    # Stale CLAIMED recovery
    stuck = bus.publish_event("stuck.job", {"id": 99}, max_retries=2)
    assert bus.claim_event(stuck.event_id, "crashed_worker") is True
    old_ts = (datetime.now(timezone.utc) - timedelta(seconds=600)).isoformat()
    with bus.db.transaction() as conn:
        conn.execute(
            "UPDATE bus_events SET claimed_at = ? WHERE event_id = ?",
            (old_ts, stuck.event_id),
        )

    recovered = bus.expire_old_events(ttl_seconds=3600, claim_timeout_seconds=60)
    assert recovered == 1
    requeued = bus.poll_events(topic="stuck.job", status=EventStatus.PENDING)
    assert len(requeued) == 1
    assert requeued[0].nack_count == 1


def test_batched_in_clauses_over_1000_records(tmp_path: Path):
    bus = UniBus(db_path=tmp_path / "batch.db")
    past_iso = (datetime.now(timezone.utc) - timedelta(seconds=120)).isoformat()

    with bus.db.transaction() as conn:
        conn.executemany(
            """
            INSERT INTO work_leases (resource_id, owner_agent, acquired_at, expires_at, ttl_seconds, scope, metadata_json)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            [(f"res_{i}", "ag", past_iso, past_iso, 10, "global", "{}") for i in range(1100)],
        )
        conn.executemany(
            """
            INSERT INTO bus_events (event_id, topic, priority, payload_json, status, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            [(f"evt_{i}", "batch.test", "NORMAL", "{}", "PENDING", past_iso) for i in range(1100)],
        )

    assert bus.reap_expired_leases() == 1100
    assert bus.expire_old_events(ttl_seconds=10) == 1100
    assert bus.purge_resolved_events(older_than_seconds=10) == 1100


def test_concurrent_wal_lease_contention(tmp_path: Path):
    bus = UniBus(db_path=tmp_path / "wal_contention.db")
    winners = []
    errors = []
    barrier = threading.Barrier(8)

    def _worker(idx: int):
        try:
            barrier.wait(timeout=5.0)
            ok, _, _ = bus.acquire_lease("shared:target", f"agent_{idx}", ttl_seconds=30)
            if ok:
                winners.append(f"agent_{idx}")
        except Exception as exc:
            errors.append(exc)

    threads = [threading.Thread(target=_worker, args=(i,)) for i in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=10.0)

    assert errors == []
    assert len(winners) == 1


def test_uds_hmac_authentication_rejects_tampered(tmp_path: Path):
    sock_path = tmp_path / "hmac.sock"
    received = []

    async def _runner():
        server = UDSServer(sock_path, secret_token="s3cr3t")
        await server.start()

        async def _sub():
            async for pkt in subscribe_uds_events(sock_path, secret_token="s3cr3t"):
                received.append(pkt)
                break

        sub_task = asyncio.create_task(_sub())
        await asyncio.sleep(0.05)

        # Unsigned / wrong-secret packet must be rejected silently
        ok_bad = await asyncio.to_thread(publish_uds_sync, {"msg": "forged"}, sock_path, "wrong-secret")
        assert ok_bad is True
        await asyncio.sleep(0.05)
        assert received == []

        # Correctly signed packet must be delivered
        ok_good = await asyncio.to_thread(publish_uds_sync, {"msg": "authentic"}, sock_path, "s3cr3t")
        assert ok_good is True
        await asyncio.wait_for(sub_task, timeout=2.0)
        await server.stop()

    asyncio.run(_runner())
    assert received == [{"msg": "authentic"}]


def test_bus_submodules_direct_contract():
    assert issubclass(UniBus, _BusLeasesMixin)
    assert issubclass(UniBus, _BusEventsMixin)
    assert issubclass(UniBus, _BusMeshMixin)
    assert _topic_to_like_pattern("task.*") == "task.%"
