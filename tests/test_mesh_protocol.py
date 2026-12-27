"""End-to-end tests for UniForge Mesh Protocol (UMP-01) 2-way & multi-way coordination."""

from __future__ import annotations

from pathlib import Path

from unibus import MeshEnvelope, UniBus
from uniforge.mesh import UniWatchMeshAdapter, build_default_mesh


def test_multiway_reactive_and_two_way_negotiation_e2e(tmp_path: Path) -> None:
    kt_file = tmp_path / "BillingScreen.kt"
    kt_file.write_text("@Suppress(\"Unused\")\nfun TotalRow() {}\n", encoding="utf-8")
    (tmp_path / "SummaryScreen.kt").write_text("fun Summary() { TotalRow() }\n", encoding="utf-8")

    bus = UniBus(db_path=tmp_path / "unibus.db", socket_path=tmp_path / "unibus.sock")
    dispatcher, ctx = build_default_mesh(
        tmp_path,
        bus=bus,
        mission_id="mission-billing",
        blast_fn=lambda _root, rel: ["SummaryScreen.kt"] if rel == "BillingScreen.kt" else [],
    )

    root_evt = UniWatchMeshAdapter.build_file_changed_envelope(
        trace_id="trace-billing-1",
        file_path="BillingScreen.kt",
        modified_symbols=["TotalRow"],
    )
    emit_res = dispatcher.emit(root_evt)
    assert emit_res["accepted"] is True

    summary = dispatcher.run_until_quiescent(max_rounds=10)
    assert summary["failed"] == 0
    assert summary["dropped_loops"] == 0
    assert summary["processed"] >= 5

    # Verify 2-way negotiation stages: PROPOSED -> CHALLENGED -> ADJUSTED_AND_CONVERGED
    stages = [item["stage"] for item in ctx.negotiation_log]
    assert "PROPOSED" in stages
    assert "CHALLENGED" in stages
    assert "ADJUSTED_AND_CONVERGED" in stages

    # Verify UniGov captured review finding, Law-000 verification failure, AND converged UI proposal
    topics = {task["topic"] for task in ctx.proposed_tasks}
    assert "mesh.review.finding" in topics
    assert "mesh.verify.failed" in topics
    assert "mesh.proposal.converged" in topics

    converged_task = next(t for t in ctx.proposed_tasks if t["topic"] == "mesh.proposal.converged")
    assert set(converged_task["payload"]["scope"]) == {"BillingScreen.kt", "SummaryScreen.kt"}

    # Verify shared blackboard has live intent & state from participating pillars
    board = {entry.pillar: entry for entry in bus.read_blackboard(mission_id="mission-billing")}
    assert {"unireview", "ui_designer", "univerify", "unigov"}.issubset(board.keys())
    assert board["univerify"].status == "BLOCKED"
    assert "Law-000" in (board["univerify"].blocking_reason or "")
    assert board["ui_designer"].status == "CONVERGED"


def test_mesh_loop_breaker_stops_infinite_ping_pong(tmp_path: Path) -> None:
    bus = UniBus(db_path=tmp_path / "unibus.db", socket_path=tmp_path / "unibus.sock")
    dispatcher, ctx = build_default_mesh(tmp_path, bus=bus, mission_id="mission-loop")

    class PingAdapter:
        pillar_name = "ping"
        subscribed_topics = ("mesh.pong",)

        def on_mesh_event(self, envelope: MeshEnvelope, bus: UniBus, ctx):
            return [
                envelope.next_hop(
                    source_pillar="ping",
                    target_pillar="pong",
                    topic="mesh.ping",
                    intent_why="Ping back",
                    idempotency_key=f"ping-{envelope.hop_count + 1}",
                )
            ]

    class PongAdapter:
        pillar_name = "pong"
        subscribed_topics = ("mesh.ping",)

        def on_mesh_event(self, envelope: MeshEnvelope, bus: UniBus, ctx):
            return [
                envelope.next_hop(
                    source_pillar="pong",
                    target_pillar="ping",
                    topic="mesh.pong",
                    intent_why="Pong back",
                    idempotency_key=f"pong-{envelope.hop_count + 1}",
                )
            ]

    dispatcher.register(PingAdapter())
    dispatcher.register(PongAdapter())

    start = MeshEnvelope(
        trace_id="trace-pingpong",
        hop_count=0,
        max_hops=2,
        idempotency_key="ping-0",
        source_pillar="uniwatch",
        target_pillar="pong",
        topic="mesh.ping",
        intent_why="Trigger bounded loop test",
    )
    assert dispatcher.emit(start)["accepted"] is True
    res = dispatcher.run_until_quiescent(max_rounds=10)
    assert res["dropped_loops"] >= 1
    assert res["processed"] == 3  # hop 0, hop 1, hop 2; hop 3 dropped by loop guard


def test_task_engine_and_cli_mesh_wiring_persists_to_state_db(tmp_path: Path) -> None:
    import json
    from typer.testing import CliRunner
    from uniforge.cli import app
    from uniforge.task_engine import TaskEngine

    ui_file = tmp_path / "CheckoutScreen.kt"
    ui_file.write_text("@Suppress(\"Unused\")\nfun PayButton() {}\n", encoding="utf-8")

    engine = TaskEngine(tmp_path)
    conn = engine._connect()
    try:
        conn.execute(
            """
            INSERT INTO tasks (task_id, parent_id, level, title, description, target_files_json, verify_cmd, status)
            VALUES ('T-UI-1', NULL, 'TASK', 'Edit checkout', 'Update PayButton', ?, '', 'READY')
            """,
            (json.dumps(["CheckoutScreen.kt"]),),
        )
        conn.commit()
    finally:
        conn.close()

    assert engine.complete_task("T-UI-1") is True
    board = engine.get_board()
    mesh_tasks = [t for t in board.next_ready_tasks if t.task_id.startswith("MESH-")]
    assert len(mesh_tasks) >= 1

    res = CliRunner().invoke(
        app,
        ["mesh", "--project", str(tmp_path), "--file", "CheckoutScreen.kt", "--mission", "cli-check", "--json"],
    )
    assert res.exit_code == 0, res.output
    data = json.loads(res.stdout)
    assert data["summary"]["failed"] == 0
    assert data["summary"]["processed"] >= 3
    assert len(data["proposed_tasks"]) >= 1
    assert any(p["persisted_to_state_db"] is True for p in data["proposed_tasks"])
    assert len(data["blackboard"]) >= 3


def test_unitie_mesh_adapter_marks_digital_twin_stale_on_watch_event(tmp_path: Path) -> None:
    from unimemory.digital_twin import DigitalTwinScanner, FreshnessState, ProjectDigitalTwin
    from uniforge.mesh.adapters import MeshTopic

    assert MeshTopic.TWIN_MARK_STALE == "mesh.twin.mark_stale"
    assert MeshTopic.ASSURANCE_EVALUATED == "mesh.assurance.evaluated"
    assert MeshTopic.DECISION_RECORDED == "mesh.decision.recorded"

    target = tmp_path / "app.py"
    target.write_text("def run() -> int:\n    return 1\n", encoding="utf-8")

    scanner = DigitalTwinScanner(tmp_path, project_id="mesh-twin-test")
    twin = scanner.scan()
    assert twin.is_verified() is True
    assert twin.is_entity_verified("file:app.py") is True

    snap_path = tmp_path / ".unimemory" / "twin.json"
    snap_path.parent.mkdir(parents=True, exist_ok=True)
    snap_path.write_text(twin.model_dump_json(indent=2), encoding="utf-8")

    bus = UniBus(db_path=tmp_path / "unibus.db", socket_path=tmp_path / "unibus.sock")
    dispatcher, ctx = build_default_mesh(
        tmp_path,
        bus=bus,
        mission_id="mission-twin-stale",
        twin_snapshot_path=snap_path,
    )

    watch_evt = UniWatchMeshAdapter.build_file_changed_envelope(
        trace_id="trace-twin-1",
        file_path="app.py",
        modified_symbols=["run"],
    )
    assert dispatcher.emit(watch_evt)["accepted"] is True

    summary = dispatcher.run_until_quiescent(max_rounds=10)
    assert summary["failed"] == 0
    assert summary["dropped_loops"] == 0

    updated = ProjectDigitalTwin.model_validate_json(snap_path.read_text(encoding="utf-8"))
    assert updated.freshness == FreshnessState.STALE
    assert updated.is_verified() is False
    assert updated.is_entity_verified("file:app.py") is False

    board = {entry.pillar: entry for entry in bus.read_blackboard(mission_id="mission-twin-stale")}
    assert "unitie" in board
    assert "unimemory" in board
    assert board["unitie"].status == "DONE"
    assert board["unimemory"].status == "DONE"


def test_unitie_mesh_adapter_skips_missing_twin_and_handles_assurance_and_decision(tmp_path: Path) -> None:
    from uniforge.mesh.adapters import UniTIEMeshAdapter

    (tmp_path / "service.py").write_text("VALUE = 42\n", encoding="utf-8")
    bus = UniBus(db_path=tmp_path / "unibus.db", socket_path=tmp_path / "unibus.sock")
    dispatcher, ctx = build_default_mesh(
        tmp_path,
        bus=bus,
        mission_id="mission-unitie-topics",
    )

    # 1. Watch event without twin snapshot skips mark_files_stale cleanly
    watch_evt = UniWatchMeshAdapter.build_file_changed_envelope(
        trace_id="trace-unitie-1",
        file_path="service.py",
    )
    assert dispatcher.emit(watch_evt)["accepted"] is True

    # 2. Assurance evaluated (failed -> BLOCKED on unitie blackboard)
    assurance_evt = UniTIEMeshAdapter.build_assurance_evaluated_envelope(
        trace_id="trace-unitie-2",
        subject="service.py",
        passed=False,
        score=0.4,
        summary="Coverage below threshold",
        evidence_ids=["ev-1"],
    )
    assert dispatcher.emit(assurance_evt)["accepted"] is True

    # 3. Decision recorded
    decision_evt = UniTIEMeshAdapter.build_decision_recorded_envelope(
        trace_id="trace-unitie-3",
        decision_id="ADR-009",
        title="Adopt UniTIE Mesh",
        outcome="ACCEPTED",
        affected_paths=["service.py"],
        rationale="Typed topics eliminate drift",
    )
    assert dispatcher.emit(decision_evt)["accepted"] is True

    summary = dispatcher.run_until_quiescent(max_rounds=10)
    assert summary["failed"] == 0
    assert summary["dropped_loops"] == 0

    stages = [entry["stage"] for entry in ctx.negotiation_log]
    assert "ASSURANCE_EVALUATED" in stages
    assert "DECISION_RECORDED" in stages

    board = {entry.pillar: entry for entry in bus.read_blackboard(mission_id="mission-unitie-topics")}
    assert board["unimemory"].status == "DONE"
    assert "skipped" in board["unimemory"].hypothesis
    assert board["unitie"].status == "DONE"
