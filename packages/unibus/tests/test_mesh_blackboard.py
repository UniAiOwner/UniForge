"""Tests for UMP-01 MeshEnvelope, loop-breaker, dedup, and Live Mesh Blackboard in UniBus."""

from __future__ import annotations

from pathlib import Path

from unibus import MeshEnvelope, UniBus


def _make_bus(tmp_path: Path) -> UniBus:
    return UniBus(db_path=tmp_path / "unibus.db", socket_path=tmp_path / "unibus.sock")


def test_mesh_envelope_loop_guard_and_dedup(tmp_path: Path) -> None:
    bus = _make_bus(tmp_path)

    root_env = MeshEnvelope(
        trace_id="trace-1",
        hop_count=0,
        max_hops=2,
        idempotency_key="k-0",
        source_pillar="uniwatch",
        target_pillar="*",
        topic="mesh.watch.file_changed",
        intent_why="File modified",
        payload={"file_path": "Screen.kt"},
    )
    first = bus.publish_mesh_envelope(root_env)
    assert first["accepted"] is True
    assert first["reason"] == "PUBLISHED"

    dup = bus.publish_mesh_envelope(root_env)
    assert dup["accepted"] is False
    assert dup["reason"] == "DUPLICATE_IDEMPOTENCY_KEY"

    hop3 = (
        root_env.next_hop(
            source_pillar="ui_designer",
            topic="mesh.proposal.created",
            intent_why="h1",
            idempotency_key="k-1",
        )
        .next_hop(
            source_pillar="unireview",
            topic="mesh.proposal.challenged",
            intent_why="h2",
            idempotency_key="k-2",
        )
        .next_hop(
            source_pillar="ui_designer",
            topic="mesh.proposal.converged",
            intent_why="h3-exceeds",
            idempotency_key="k-3",
        )
    )
    assert hop3.hop_count == 3
    dropped = bus.publish_mesh_envelope(hop3)
    assert dropped["accepted"] is False
    assert dropped["reason"] == "LOOP_GUARD_DROPPED"


def test_mesh_blackboard_upsert_read_and_reap(tmp_path: Path) -> None:
    bus = _make_bus(tmp_path)

    entry = bus.upsert_blackboard(
        mission_id="m-1",
        pillar="unireview",
        status="CHALLENGED",
        intent_why="Preventing downstream regression",
        hypothesis="2 callers impacted",
        affected_paths=["Theme.kt", "BillingScreen.kt"],
        blocking_reason="Blast radius > 1",
        trace_id="trace-1",
        ttl_seconds=120,
    )
    assert entry.entry_id == "m-1:unireview"
    assert entry.get_affected_paths() == ["Theme.kt", "BillingScreen.kt"]

    active = bus.read_blackboard(mission_id="m-1")
    assert len(active) == 1
    assert active[0].status == "CHALLENGED"
    assert bus.status()["blackboard_entries"] == 1

    bus.upsert_blackboard(
        mission_id="m-1",
        pillar="uniwatch",
        status="DONE",
        intent_why="Expired sentinel note",
        ttl_seconds=1,
    )
    with bus.db.transaction() as conn:
        conn.execute(
            "UPDATE mesh_blackboard SET expires_at = '2020-01-01T00:00:00+00:00' WHERE pillar = 'uniwatch'"
        )
    reaped = bus.reap_expired_blackboard()
    assert reaped == 1
    assert len(bus.read_blackboard(mission_id="m-1", active_only=True)) == 1
