"""UF-MA-06: 20-Case Test Matrix for Append-Only Agent Turn Ledger."""

from __future__ import annotations

import json
import sqlite3
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from uniforge.skill_runtime import LiveUniMemoryPort
from unigov.turn_ledger import (
    MAX_EVENT_PAYLOAD_BYTES,
    TURN_LEDGER_SCHEMA_VERSION,
    AgentTurnLedger,
    EventType,
    TurnLedgerError,
    TurnStatus,
)


def _ledger(tmp_path: Path) -> AgentTurnLedger:
    ws = tmp_path / "ws"
    ws.mkdir(exist_ok=True)
    return AgentTurnLedger(tmp_path / "turn_ledger.db", workspace_root=ws)


def test_01_event_creation_and_persistence(tmp_path: Path) -> None:
    ledger = _ledger(tmp_path)
    turn = ledger.start_turn(task_id="UF-MA-06", execution_id="exec-1", agent_id="agent-a")
    evt = ledger.record_decision(
        turn_id=turn["turn_id"], decision_id="dec-1", decision_type="PLAN", summary="Start"
    )
    assert evt["turn_id"] == turn["turn_id"]
    assert len(ledger.list_events(turn["turn_id"])) == 1


def test_02_unique_event_ids(tmp_path: Path) -> None:
    ledger = _ledger(tmp_path)
    turn = ledger.start_turn(task_id="T1", execution_id="E1", agent_id="A1")
    e1 = ledger.record_decision(turn_id=turn["turn_id"], decision_id="d1", decision_type="P", summary="s1")
    e2 = ledger.record_decision(turn_id=turn["turn_id"], decision_id="d2", decision_type="P", summary="s2")
    assert e1["event_id"] != e2["event_id"]


def test_03_append_only_api_surface(tmp_path: Path) -> None:
    ledger = _ledger(tmp_path)
    for forbidden in ("delete_event", "update_event", "truncate_events", "rewrite_turn"):
        assert not hasattr(ledger, forbidden)


def test_04_event_ordering(tmp_path: Path) -> None:
    ledger = _ledger(tmp_path)
    turn = ledger.start_turn(task_id="T1", execution_id="E1", agent_id="A1")
    for idx in range(5):
        ledger.record_decision(turn_id=turn["turn_id"], decision_id=f"d-{idx}", decision_type="P", summary=str(idx))
    events = ledger.list_events(turn["turn_id"])
    assert [e["seq_id"] for e in events] == sorted(e["seq_id"] for e in events)


def test_05_duplicate_idempotency_key_returns_existing(tmp_path: Path) -> None:
    ledger = _ledger(tmp_path)
    turn = ledger.start_turn(task_id="T1", execution_id="E1", agent_id="A1")
    e1 = ledger.record_decision(
        turn_id=turn["turn_id"], decision_id="d1", decision_type="P", summary="s1", idempotency_key="idem-1"
    )
    e2 = ledger.record_decision(
        turn_id=turn["turn_id"], decision_id="d1", decision_type="P", summary="s1", idempotency_key="idem-1"
    )
    assert e1["event_id"] == e2["event_id"]
    assert len(ledger.list_events(turn["turn_id"])) == 1


def test_06_concurrent_writes_eight_workers(tmp_path: Path) -> None:
    ledger = _ledger(tmp_path)
    turn = ledger.start_turn(task_id="T1", execution_id="E1", agent_id="A1")
    n = 8
    barrier = threading.Barrier(n)

    def _worker(idx: int) -> str:
        barrier.wait(timeout=5)
        evt = ledger.record_tool_call(
            turn_id=turn["turn_id"],
            tool_id=f"tool-{idx}",
            invocation_id=f"inv-{idx}",
            input_summary={"i": idx},
            output_summary={"ok": True},
            status="SUCCESS",
        )
        return evt["event_id"]

    with ThreadPoolExecutor(max_workers=n) as pool:
        ids = list(pool.map(_worker, range(n)))
    assert len(set(ids)) == n
    ok, _ = ledger.verify_turn_integrity(turn["turn_id"])
    assert ok is True


def test_07_atomicity_missing_turn_leaves_no_events(tmp_path: Path) -> None:
    ledger = _ledger(tmp_path)
    with pytest.raises(TurnLedgerError, match="not found"):
        ledger.record_decision(turn_id="turn-missing", decision_id="d1", decision_type="P", summary="x")
    conn = sqlite3.connect(ledger.db_path)
    assert conn.execute("SELECT COUNT(*) FROM turn_events").fetchone()[0] == 0
    conn.close()


def test_08_process_interruption_and_recovery(tmp_path: Path) -> None:
    ledger = _ledger(tmp_path)
    turn = ledger.start_turn(task_id="T1", execution_id="E1", agent_id="A1")
    restarted = AgentTurnLedger(ledger.db_path, workspace_root=ledger.workspace_root)
    recovered = restarted.recover_interrupted_turns()
    assert recovered == [turn["turn_id"]]
    t_after = restarted.get_turn(turn["turn_id"])
    assert t_after is not None and t_after["status"] == TurnStatus.INTERRUPTED.value


def test_09_schema_validation_rejects_empty_turn_fields(tmp_path: Path) -> None:
    ledger = _ledger(tmp_path)
    with pytest.raises(TurnLedgerError):
        ledger.start_turn(task_id="", execution_id="E1", agent_id="A1")


def test_10_schema_version_and_idempotent_reinit(tmp_path: Path) -> None:
    ledger = _ledger(tmp_path)
    _ = AgentTurnLedger(ledger.db_path, workspace_root=ledger.workspace_root)
    conn = sqlite3.connect(ledger.db_path)
    versions = conn.execute("SELECT version FROM turn_ledger_schema_version").fetchall()
    conn.close()
    assert versions == [(TURN_LEDGER_SCHEMA_VERSION,)]


def test_11_secret_redaction_before_persistence(tmp_path: Path) -> None:
    ledger = _ledger(tmp_path)
    turn = ledger.start_turn(task_id="T1", execution_id="E1", agent_id="A1")
    ledger.record_tool_call(
        turn_id=turn["turn_id"],
        tool_id="cli",
        invocation_id="inv-sec",
        input_summary={"passphrase": "my-secret-passphrase", "api_key": "sk-" + "1234567890abcdef1234"},
        output_summary={"note": "Bearer eyJhbGciOiJIUzI1NiJ9.payload.sig"},
        status="SUCCESS",
    )
    raw_db_text = json.dumps(ledger.list_events(turn["turn_id"]))
    assert "my-secret-passphrase" not in raw_db_text
    assert ("sk-" + "1234567890abcdef1234") not in raw_db_text
    assert "eyJhbGciOiJIUzI1NiJ9" not in raw_db_text


def test_12_workspace_path_confinement(tmp_path: Path) -> None:
    ledger = _ledger(tmp_path)
    turn = ledger.start_turn(task_id="T1", execution_id="E1", agent_id="A1")
    with pytest.raises(TurnLedgerError, match="traversal"):
        ledger.record_file_change(turn_id=turn["turn_id"], file_path="../../etc/passwd", change_type="READ")
    with pytest.raises(TurnLedgerError, match="escapes"):
        ledger.record_file_change(turn_id=turn["turn_id"], file_path="/etc/passwd", change_type="READ")
    evt = ledger.record_file_change(
        turn_id=turn["turn_id"], file_path="src/app.py", change_type="EDIT", after_digest="abc"
    )
    assert json.loads(evt["payload_json"])["file_path"] == "src/app.py"


def test_13_malformed_and_oversized_payload_rejected(tmp_path: Path) -> None:
    ledger = _ledger(tmp_path)
    turn = ledger.start_turn(task_id="T1", execution_id="E1", agent_id="A1")
    with pytest.raises(TurnLedgerError, match="bytes limit"):
        ledger.append_event(
            turn_id=turn["turn_id"],
            event_type=EventType.DECISION,
            payload={"blob": "x" * (MAX_EVENT_PAYLOAD_BYTES + 100)},
        )


def test_14_bounded_retrieval_and_pagination(tmp_path: Path) -> None:
    ledger = _ledger(tmp_path)
    turn = ledger.start_turn(task_id="T1", execution_id="E1", agent_id="A1")
    for idx in range(10):
        ledger.record_decision(turn_id=turn["turn_id"], decision_id=f"d-{idx}", decision_type="P", summary=str(idx))
    page1 = ledger.list_events(turn["turn_id"], limit=4, offset=0)
    page2 = ledger.list_events(turn["turn_id"], limit=4, offset=4)
    assert len(page1) == 4 and len(page2) == 4
    assert page1[-1]["seq_id"] < page2[0]["seq_id"]


def test_15_digest_and_hash_chain_tamper_detection(tmp_path: Path) -> None:
    ledger = _ledger(tmp_path)
    turn = ledger.start_turn(task_id="T1", execution_id="E1", agent_id="A1")
    ledger.record_test_run(
        turn_id=turn["turn_id"], suite_id="s1", command="pytest", passed=5, failed=0, skipped=0
    )
    assert ledger.verify_turn_integrity(turn["turn_id"])[0] is True
    conn = sqlite3.connect(ledger.db_path)
    conn.execute("UPDATE turn_events SET payload_json = '{\"tampered\":true}' WHERE turn_id = ?", (turn["turn_id"],))
    conn.commit()
    conn.close()
    ok, msg = ledger.verify_turn_integrity(turn["turn_id"])
    assert ok is False and "HASH_MISMATCH" in msg


def test_16_invalid_lifecycle_transitions_rejected(tmp_path: Path) -> None:
    ledger = _ledger(tmp_path)
    turn = ledger.start_turn(task_id="T1", execution_id="E1", agent_id="A1")
    ledger.transition_turn(turn_id=turn["turn_id"], target_status=TurnStatus.COMPLETED)
    with pytest.raises(TurnLedgerError, match="INVALID_TURN_TRANSITION"):
        ledger.transition_turn(turn_id=turn["turn_id"], target_status=TurnStatus.RUNNING)


def test_17_governance_reference_is_non_authoritative(tmp_path: Path) -> None:
    ledger = _ledger(tmp_path)
    turn = ledger.start_turn(task_id="T1", execution_id="E1", agent_id="A1")
    evt = ledger.record_governance_ref(
        turn_id=turn["turn_id"],
        approval_request_id="apr-1",
        credential_id="cred-1",
        verification_outcome="PENDING_APPROVAL",
    )
    assert json.loads(evt["payload_json"])["authoritative"] is False


def test_18_no_approval_authority_escalation(tmp_path: Path) -> None:
    ledger = _ledger(tmp_path)
    assert not hasattr(ledger, "approve_task")
    assert not hasattr(ledger, "record_human_decision")


def test_19_no_unauthorized_canonical_promotion(tmp_path: Path) -> None:
    ledger = _ledger(tmp_path)
    assert not hasattr(ledger, "promote_proposal")
    assert not hasattr(ledger, "sync_skill_to_all_environments")


def test_20_integration_with_live_unimemory_port(tmp_path: Path) -> None:
    mem_db = tmp_path / "memory.db"
    tl_db = tmp_path / "turn_ledger.db"
    port = LiveUniMemoryPort(
        db_path=mem_db, turn_ledger_db_path=tl_db, workspace_root=tmp_path
    )
    port.record_experience(
        correlation_id="corr-ma06",
        trace={
            "task_id": "UF-MA-06",
            "execution_id": "exec-ma06",
            "objective": "Verify turn ledger runtime integration",
            "selected_skills": ["unigov"],
            "verification_status": "VERIFIED_PASS",
            "governance_decision_id": "gov-1",
            "approval_request_id": "apr-1",
            "credential_id": "cred-1",
            "verified_success": True,
        },
    )
    ledger = AgentTurnLedger(tl_db, workspace_root=tmp_path)
    turns = ledger.list_turns(task_id="UF-MA-06")
    assert len(turns) == 1 and turns[0]["status"] == "COMPLETED"
    ok, _ = ledger.verify_turn_integrity(turns[0]["turn_id"])
    assert ok is True
