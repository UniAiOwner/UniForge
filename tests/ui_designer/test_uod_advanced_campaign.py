"""Tests for UOD-02 (Contextual Intent), UOD-03 (Reversible Actions), UOD-04 (Smoothness), and UOD-05 (Integration)."""

from __future__ import annotations

import concurrent.futures

import pytest

from uniforge.ui_designer.architecture.reversible_actions import ReversibleActionEngine
from uniforge.ui_designer.design_intelligence.contextual_intent import (
    ContextualIntentEngine,
    ContextualTrigger,
)
from uniforge.ui_designer.design_system.smoothness_budget import (
    SmoothnessBudgetSpec,
    decide_loading_indicator,
    evaluate_frame_pacing,
    evaluate_pagination,
    evaluate_touch_feedback,
)


def test_uod02_contextual_intent_safeguards() -> None:
    engine = ContextualIntentEngine()

    # Low confidence (< 0.65) -> NO_RECOMMENDATION
    low_trig = ContextualTrigger(
        event_id="ev-low",
        source="clipboard",
        signal_type="gstin_format",
        confidence_hint=0.64,
        timestamp_ms=1000,
    )
    low_rec = engine.recommend(low_trig)
    assert low_rec.intent_id == "NO_RECOMMENDATION"
    assert low_rec.auto_executed is False

    # Unknown signal -> fail closed
    unk_trig = ContextualTrigger(
        event_id="ev-unk",
        source="unknown",
        signal_type="arbitrary_blob",
        confidence_hint=0.99,
        timestamp_ms=1001,
    )
    assert engine.recommend(unk_trig).intent_id == "NO_RECOMMENDATION"

    # Valid trigger -> OriginIsland transitions to ACTION_REQUIRED, never auto-executes, no PII in telemetry
    ok_trig = ContextualTrigger(
        event_id="ev-scan-1",
        source="barcode_scan",
        signal_type="gs1_datamatrix",
        confidence_hint=0.92,
        timestamp_ms=1002,
    )
    rec = engine.recommend(ok_trig)
    assert rec.intent_id == "SCAN_LOOKUP"
    assert rec.island.current_state == "ACTION_REQUIRED"
    assert rec.requires_user_action is True
    assert rec.auto_executed is False
    assert "pii_redacted=true" in rec.telemetry_summary

    # Replay / duplicate event rejected
    dup_rec = engine.recommend(ok_trig)
    assert dup_rec.intent_id == "NO_RECOMMENDATION"
    assert "duplicate_rejected" in dup_rec.telemetry_summary

    # Deterministic ranking
    ranked = engine.rank_recommendations([
        ContextualTrigger(event_id="ev-r1", source="clipboard", signal_type="phone_10d", confidence_hint=0.78, timestamp_ms=10),
        ContextualTrigger(event_id="ev-r2", source="connectivity", signal_type="printer_disconnected", confidence_hint=0.95, timestamp_ms=11),
    ])
    assert [r.intent_id for r in ranked] == ["PRINTER_RECONNECT", "CUSTOMER_LOOKUP"]


def test_uod03_adversarial_consent_rollback_replay_and_audit() -> None:
    eng = ReversibleActionEngine()
    state = {"printer": "disconnected", "count": 1}
    payload = {"target": "printer_1", "password": "secret-password", "clipboard_raw": "sensitive-text"}

    # 1. Execution without consent -> PermissionError
    no_consent = eng.create_approval("a1", "reconnect", "hardware:printer", payload, "nonce-11111111", 5000, False)
    with pytest.raises(PermissionError):
        eng.execute("a1", "reconnect", "hardware:printer", payload, state, lambda s: {**s, "printer": "ok"}, no_consent, 1000)
    assert state["printer"] == "disconnected"

    # 2. Expired approval -> PermissionError
    valid_appr = eng.create_approval("a2", "reconnect", "hardware:printer", payload, "nonce-22222222", 2000, True)
    with pytest.raises(PermissionError, match="expired"):
        eng.execute("a2", "reconnect", "hardware:printer", payload, state, lambda s: {**s, "printer": "ok"}, valid_appr, 3000)

    # 3. Modified action/payload after approval -> PermissionError
    with pytest.raises(PermissionError, match="modified"):
        eng.execute("a2", "reconnect", "hardware:printer", {**payload, "target": "printer_2"}, state, lambda s: s, valid_appr, 1500)

    # 4. Invalid permission scope -> PermissionError
    with pytest.raises(PermissionError, match="scope"):
        eng.execute("a2", "reconnect", "admin:root", payload, state, lambda s: s, valid_appr, 1500)

    # 5. Successful execution + sensitive redaction in audit + idempotency
    rec = eng.execute(
        "a2", "reconnect", "hardware:printer", payload, state,
        lambda s: {**s, "printer": "connected"}, valid_appr, 1500, idempotency_key="idem-a2"
    )
    assert rec.state == "EXECUTED"
    assert state["printer"] == "connected"
    assert rec.payload["password"] == "[REDACTED]"
    assert rec.payload["clipboard_raw"] == "[REDACTED]"

    # 6. Duplicate idempotency key blocked
    with pytest.raises(ValueError, match="Duplicate execution"):
        eng.execute("a2b", "reconnect", "hardware:printer", payload, state, lambda s: s, valid_appr, 1600, idempotency_key="idem-a2")

    # 7. Replay nonce blocked
    with pytest.raises(PermissionError, match="replay"):
        eng.execute("a2", "reconnect", "hardware:printer", payload, state, lambda s: s, valid_appr, 1600)

    # 8. Unauthorized undo blocked -> authorized undo restores exact state
    with pytest.raises(PermissionError):
        eng.undo("a2", state, None, 1700)
    undo_appr = eng.create_approval("a2", "undo", "hardware:printer", payload, "nonce-undo-111", 5000, True)
    undone = eng.undo("a2", state, undo_appr, 1700)
    assert undone.state == "REVERTED"
    assert state["printer"] == "disconnected"

    # 9. Execution failure triggers automatic snapshot rollback
    fail_appr = eng.create_approval("a3", "mutate", "app:data", payload, "nonce-33333333", 5000, True)

    def _boom(s: dict[str, object]) -> dict[str, object]:
        s["count"] = 999
        raise RuntimeError("boom")

    failed_rec = eng.execute("a3", "mutate", "app:data", payload, state, _boom, fail_appr, 1800)
    assert failed_rec.state == "REVERTED"
    assert state["count"] == 1

    # 10. Non-reversible rollback -> ROLLBACK_FAILED
    nonrev_appr = eng.create_approval("a4", "send", "app:data", payload, "nonce-44444444", 5000, True)
    eng.execute("a4", "send", "app:data", payload, state, lambda s: {**s, "count": 2}, nonrev_appr, 1900, recovery_strategy="non_reversible")
    undo_a4 = eng.create_approval("a4", "undo", "app:data", payload, "nonce-44445555", 5000, True)
    assert eng.undo("a4", state, undo_a4, 1950).state == "ROLLBACK_FAILED"

    # 11. Audit persistence failure propagates
    audit_fail_appr = eng.create_approval("a5", "write", "app:data", payload, "nonce-55555555", 5000, True)
    with pytest.raises(OSError):
        eng.execute("a5", "write", "app:data", payload, state, lambda s: s, audit_fail_appr, 1960, audit_writer=lambda _: (_ for _ in ()).throw(OSError("disk full")))

    # 12. Concurrent execution safety
    def _worker(idx: int) -> bool:
        a = eng.create_approval(f"conc-{idx}", "inc", "app:data", payload, f"nonce-conc-{idx:04d}", 9000, True)
        r = eng.execute(f"conc-{idx}", "inc", "app:data", payload, {"c": idx}, lambda s: {"c": int(s["c"]) + 1}, a, 2000)
        return r.state == "EXECUTED"

    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        assert all(pool.map(_worker, range(8)))


def test_uod04_smoothness_budgets_and_boundaries() -> None:
    budget = SmoothnessBudgetSpec()

    # Touch feedback boundaries: 99ms, 100ms pass; 101ms fails
    assert evaluate_touch_feedback(1000, 1099, budget)[0] is True
    assert evaluate_touch_feedback(1000, 1100, budget)[0] is True
    ok101, lat101, viol101 = evaluate_touch_feedback(1000, 1101, budget)
    assert ok101 is False and lat101 == 101 and viol101 is not None

    # Loading indicator boundaries: 100ms, 299ms, 300ms, 301ms, 1000ms
    assert decide_loading_indicator(100, True, budget) == "none"
    assert decide_loading_indicator(299, True, budget) == "subtle_spinner"
    assert decide_loading_indicator(300, True, budget) == "subtle_spinner"
    assert decide_loading_indicator(301, True, budget) == "skeleton"
    assert decide_loading_indicator(1000, False, budget) == "progress_indicator"

    # Pagination boundaries: 50 pass, 51 unpaginated fails, duplicate page fails, missing keys fails
    assert evaluate_pagination(50, False, True, False, budget)[0] is True
    assert evaluate_pagination(0, False, True, False, budget)[0] is True
    assert evaluate_pagination(51, False, True, False, budget)[0] is False
    assert evaluate_pagination(51, True, True, False, budget)[0] is True
    assert evaluate_pagination(20, True, False, False, budget)[0] is False
    assert evaluate_pagination(20, True, True, True, budget)[0] is False

    # Frame pacing: 60/90/120Hz, uninstrumented conditional, insufficient samples
    assert evaluate_frame_pacing([], 60, False, budget).status == "CONDITIONAL_UNINSTRUMENTED"
    small = evaluate_frame_pacing([8.0, 9.0], 60, True, budget)
    assert small.status == "PASS" and small.percentiles_reliable is False and small.p50_ms is None
    pass_120 = evaluate_frame_pacing([7.5] * 25, 120, True, budget)
    assert pass_120.status == "PASS" and pass_120.percentiles_reliable is True and pass_120.p95_ms == 7.5
    fail_90 = evaluate_frame_pacing([10.0] * 20 + [12.5], 90, True, budget)
    assert fail_90.status == "FAIL" and fail_90.janky_frame_count == 1


def test_uod05_end_to_end_integrated_flow() -> None:
    intent_engine = ContextualIntentEngine()
    action_engine = ReversibleActionEngine()
    app_state = {"printer_connected": False}

    trig = ContextualTrigger(
        event_id="e2e-1",
        source="connectivity",
        signal_type="printer_disconnected",
        confidence_hint=0.95,
        timestamp_ms=1000,
    )
    rec = intent_engine.recommend(trig)
    assert rec.island.current_state == "ACTION_REQUIRED"
    assert rec.auto_executed is False

    # Immediate tap feedback within <=100ms budget
    assert evaluate_touch_feedback(1000, 1045)[0] is True

    # Explicit user approval -> execution -> audit -> undo -> verified rollback
    appr = action_engine.create_approval(
        rec.event_id, rec.action_id, "hardware:printer", {"action": rec.action_id}, "nonce-e2e-9999", 5000, True
    )
    exec_rec = action_engine.execute(
        rec.event_id, rec.action_id, "hardware:printer", {"action": rec.action_id},
        app_state, lambda s: {**s, "printer_connected": True}, appr, 1050, idempotency_key="e2e-1"
    )
    assert exec_rec.state == "EXECUTED" and app_state["printer_connected"] is True
    assert len(action_engine.audit_log) == 1

    undo_appr = action_engine.create_approval(
        rec.event_id, "undo", "hardware:printer", {"action": rec.action_id}, "nonce-e2e-undo", 5000, True
    )
    undone = action_engine.undo(rec.event_id, app_state, undo_appr, 1200)
    assert undone.state == "REVERTED" and app_state["printer_connected"] is False
