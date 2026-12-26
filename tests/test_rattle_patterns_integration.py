"""Tests for RATTLE-UF-01 patterns integrated into UniBus, UMP-01 Mesh, UniVerify, and UniReview."""

from __future__ import annotations

from pathlib import Path

from unibus import UniBus, ViewClock
from uniforge.mesh import UniWatchMeshAdapter, build_default_mesh
from unireview.engine import UniReviewEngine
from univerify.formal.models import BinOp, CmpOp, IntConst, ProofObligation, VarRef
from univerify.z3_prover import FormalZ3Prover


def test_unibus_leveled_leases_and_vector_clock_race(tmp_path: Path) -> None:
    bus = UniBus(db_path=tmp_path / "unibus.db", socket_path=tmp_path / "unibus.sock")

    ok1, rec1, _ = bus.acquire_leveled_lease("res:low", "agent-a", level=1, held_levels=[])
    assert ok1 is True and rec1 is not None

    bad_ok, bad_rec, bad_msg = bus.acquire_leveled_lease("res:bad", "agent-a", level=1, held_levels=[1])
    assert bad_ok is False and bad_rec is None
    assert "LEASE_ORDER_VIOLATION" in bad_msg

    ok2, _, _ = bus.acquire_leveled_lease("res:high", "agent-a", level=2, held_levels=[1])
    assert ok2 is True

    view_a = ViewClock()
    seq_a = view_a.advance("agent-a")
    view_b = ViewClock()
    assert UniBus.detect_concurrent_write_race(
        prior_agent="agent-a",
        prior_seq=seq_a,
        prior_writes=True,
        current_writes=True,
        current_view=view_b,
    ) is True
    synced_b = view_b.join(view_a)
    assert UniBus.detect_concurrent_write_race(
        prior_agent="agent-a",
        prior_seq=seq_a,
        prior_writes=True,
        current_writes=True,
        current_view=synced_b,
    ) is False


def test_mesh_red_green_early_cutoff_and_toctou_guard(tmp_path: Path) -> None:
    src = tmp_path / "module.py"
    src.write_text("def compute(x: int) -> int:\n    return x + 1\n", encoding="utf-8")

    bus = UniBus(db_path=tmp_path / "mesh.db", socket_path=tmp_path / "mesh.sock")
    dispatcher, ctx = build_default_mesh(
        tmp_path,
        bus=bus,
        mission_id="m-rg",
        blast_fn=lambda _root, rel: ["caller.py"] if rel == "module.py" else [],
    )

    # First edit: CHANGED -> triggers UniReview finding
    dispatcher.emit(UniWatchMeshAdapter.build_file_changed_envelope(trace_id="t1", file_path="module.py"))
    dispatcher.run_until_quiescent(max_rounds=6)
    assert len(ctx.proposed_tasks) == 1

    # Comment-only edit: signature unchanged -> EARLY_CUTOFF skips downstream cascade
    src.write_text("# comment updated\ndef compute(x: int) -> int:\n    return x + 1\n", encoding="utf-8")
    dispatcher.emit(UniWatchMeshAdapter.build_file_changed_envelope(trace_id="t2", file_path="module.py"))
    dispatcher.run_until_quiescent(max_rounds=6)
    assert len(ctx.proposed_tasks) == 1  # No new downstream task!
    board = {b.pillar: b for b in bus.read_blackboard(mission_id="m-rg")}
    assert "EARLY_CUTOFF" in board["unireview"].intent_why

    # TOCTOU test: mutate file during verify_fn
    def mutating_verify(p: Path) -> tuple[bool, str]:
        p.write_text("def compute(x: int) -> int:\n    return x + 2\n", encoding="utf-8")
        return True, "ok"

    bus2 = UniBus(db_path=tmp_path / "mesh2.db", socket_path=tmp_path / "mesh2.sock")
    d2, ctx2 = build_default_mesh(tmp_path, bus=bus2, mission_id="m-toctou", verify_fn=mutating_verify)
    d2.emit(UniWatchMeshAdapter.build_file_changed_envelope(trace_id="t3", file_path="module.py"))
    d2.run_until_quiescent(max_rounds=6)
    assert any(t["topic"] == "mesh.verify.failed" and "TOCTOU" in t["payload"]["reason"] for t in ctx2.proposed_tasks)


def test_univerify_z3_emits_smt2_and_counterexample() -> None:
    obligation = ProofObligation(
        obligation_id="RATTLE-BOUND-CHECK",
        obligation_type="INVARIANT",
        description="x >= 0 implies x + 1 > 5",
        variables={"x": "int"},
        assumptions=[CmpOp(op=">=", left=VarRef(name="x"), right=IntConst(value=0))],
        property_expr=CmpOp(
            op=">",
            left=BinOp(op="+", left=VarRef(name="x"), right=IntConst(value=1)),
            right=IntConst(value=5),
        ),
    )
    res = FormalZ3Prover.prove_obligation(obligation)
    assert res.is_satisfied is False
    assert res.proof_status == "REFUTED"
    assert res.counter_example is not None and "x" in res.counter_example
    assert res.smt2_assertions is not None and "(check-sat)" in res.smt2_assertions


def test_unireview_supports_rust_rattle_and_boundary_axioms(tmp_path: Path) -> None:
    (tmp_path / "lib.rt").write_text(
        "pub fn demo() {\n    unsafe { ptr_write() }\n}\n",
        encoding="utf-8",
    )
    (tmp_path / "proof.antt").write_text("thm : 1 ≡ 1\nthm = refl\n", encoding="utf-8")
    (tmp_path / "test_demo.py").write_text("def test_ok():\n    assert True\n", encoding="utf-8")

    rep = UniReviewEngine().review_repo(tmp_path)
    assert rep.files_reviewed == 3
    assert any(ax["kind"] == "UNSAFE_BLOCK" and ax["file"] == "lib.rt" for ax in rep.boundary_axioms)
