"""
UV-C3 UniGov Default Verification Activation & Adversarial Tests (C3-ADV-01..C3-ADV-20).
"""

from __future__ import annotations

import json
import shutil
import sqlite3
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest
import typer

from unigov.db import init_schema
from unigov.executor import verify_and_unlock
from unigov.verification_policy import (
    map_decision_to_governance_action,
    validate_univerify_response,
)
from univerify.execution.uniexec_adapter import compute_workspace_digest
from univerify.integrations.unibus_publisher import UniBusLifecyclePublisher
from univerify.integrations.unigov_adapter import (
    UniGovVerificationAdapter,
    VerificationRequest,
    VerificationResponse,
    validate_verification_response,
)
from univerify.integrations.uniwatch_adapter import UniWatchReverificationAdapter


def _init_task_db(ws: Path, verify_cmd: str) -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    init_schema(conn)
    with conn:
        conn.execute(
            """
            INSERT INTO tasks (task_id, level, title, description, target_files_json, verify_cmd, status)
            VALUES ('T-C3', 'TASK', 'UV-C3 Task', 'Default UniVerify verification', ?, ?, 'READY')
            """,
            (json.dumps(["app.py"]), verify_cmd),
        )
    return conn


def test_c3_adv_01_default_executor_routes_through_univerify_not_legacy(tmp_path: Path) -> None:
    (tmp_path / "app.py").write_text("x = 1\n", encoding="utf-8")
    conn = _init_task_db(tmp_path, "python -c \"assert True\"")

    with patch(
        "unigov.executor._run_verify_in_sandbox",
        side_effect=AssertionError("Legacy _run_verify_in_sandbox must NOT be called by default!"),
    ):
        if shutil.which("bwrap") is None:
            pytest.skip("bwrap required for live default route test")
        verify_and_unlock("T-C3", conn=conn, repo_root=tmp_path)

    row = conn.execute("SELECT status FROM tasks WHERE task_id = 'T-C3'").fetchone()
    assert row["status"] == "COMPLETED"
    vr = conn.execute("SELECT sandbox_backend FROM verification_runs WHERE task_id = 'T-C3'").fetchone()
    assert vr["sandbox_backend"] == "univerify-uniexec-adapter"


def test_c3_adv_02_and_03_adapter_unavailable_fails_closed_no_legacy_fallback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "app.py").write_text("x = 1\n", encoding="utf-8")
    conn = _init_task_db(tmp_path, "python -c \"assert True\"")

    import builtins

    real_import = builtins.__import__

    def _block_univerify(name: str, *args: Any, **kwargs: Any) -> Any:
        if name.startswith("univerify.integrations.unigov_adapter"):
            raise ImportError("Simulated UniVerify adapter missing")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", _block_univerify)
    with patch(
        "unigov.executor._run_verify_in_sandbox",
        side_effect=AssertionError("Silent legacy fallback is forbidden!"),
    ):
        with pytest.raises(typer.Exit) as exc:
            verify_and_unlock("T-C3", conn=conn, repo_root=tmp_path)
    assert exc.value.exit_code == 1
    vr = conn.execute("SELECT status FROM verification_runs WHERE task_id = 'T-C3'").fetchone()
    assert vr["status"] == "SANDBOX_UNAVAILABLE"


def test_c3_adv_04_fabricated_pass_without_digests_rejected() -> None:
    ok, errs = validate_univerify_response(
        {"task_id": "T-C3", "decision_status": "PASS", "verifier": "univerify"},
        expected_task_id="T-C3",
    )
    assert ok is False
    assert "MISSING_ARTIFACT_DIGEST" in errs


def test_c3_adv_05_unknown_decision_rejected_fail_closed() -> None:
    with pytest.raises(ValueError):
        map_decision_to_governance_action("MAYBE")
    ok, errs = validate_univerify_response(
        {"task_id": "T-C3", "decision_status": "MAYBE"},
        expected_task_id="T-C3",
    )
    assert ok is False
    assert any("UNKNOWN_DECISION" in e for e in errs)


def test_c3_adv_06_request_id_substitution_rejected() -> None:
    req = VerificationRequest(request_id="req-1", artifact_id="a1", artifact_digest="d" * 64)
    resp = VerificationResponse(
        request_id="req-OTHER",
        artifact_digest="d" * 64,
        decision="PASS",
        evidence_digest="e" * 64,
    )
    ok, errs = validate_verification_response(req, resp)
    assert ok is False
    assert any("REQUEST_ID_MISMATCH" in e for e in errs)


def test_c3_adv_07_artifact_digest_substitution_invalid(tmp_path: Path) -> None:
    (tmp_path / "app.py").write_text("x = 1\n", encoding="utf-8")
    req = VerificationRequest(
        request_id="req-d",
        artifact_id="app.py",
        artifact_digest="0" * 64,
    )
    resp = UniGovVerificationAdapter().verify_request(
        req,
        workspace_root=tmp_path,
        test_command="python -c \"assert True\"",
        execution_required=False,
    )
    assert resp.decision == "INVALID"
    assert any("ARTIFACT_DIGEST_MISMATCH" in d for d in resp.diagnostics)


def test_c3_adv_08_and_15_uniwatch_invalidation_on_artifact_change(tmp_path: Path) -> None:
    watch = UniWatchReverificationAdapter()
    code_v1 = "def f(): return 1\n"
    req_reverify, d1 = watch.requires_reverification("app.py", code_v1)
    assert req_reverify is True
    watch.record_verified("app.py", d1)
    req_again, _ = watch.requires_reverification("app.py", code_v1)
    assert req_again is False

    # Modify artifact -> old PASS invalidated
    code_v2 = "def f(): return 2\n"
    req_after_edit, d2 = watch.requires_reverification("app.py", code_v2)
    assert req_after_edit is True
    assert d2 != d1


def test_c3_adv_09_duplicate_request_is_idempotent(tmp_path: Path) -> None:
    (tmp_path / "app.py").write_text("x = 1\n", encoding="utf-8")
    digest = compute_workspace_digest(tmp_path)
    adapter = UniGovVerificationAdapter()
    req = VerificationRequest(
        request_id="req-idem",
        artifact_id="app.py",
        artifact_digest=digest,
        idempotency_key="idem-key-1",
    )
    r1 = adapter.verify_request(req, workspace_root=tmp_path, test_command="", execution_required=False)
    r2 = adapter.verify_request(req, workspace_root=tmp_path, test_command="", execution_required=False)
    assert r1.verification_id == r2.verification_id


def test_c3_adv_11_uniexec_failure_returns_incomplete(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / "app.py").write_text("x = 1\n", encoding="utf-8")
    monkeypatch.setattr("uniexec.runtime.discover_delegated_cgroup_parent", lambda: None)
    res = UniGovVerificationAdapter().verify_task_workspace(
        task_id="T-INC",
        workspace_root=tmp_path,
        test_command="python -c \"assert True\"",
    )
    assert res["decision_status"] == "INCOMPLETE"
    assert res["passed"] is False


def test_c3_adv_12_13_14_unibus_signing_and_unavailable_resilience(tmp_path: Path) -> None:
    from unibus.uds import verify_ipc_payload

    class _RecordingBus:
        def __init__(self) -> None:
            self.events: list[tuple[str, dict[str, Any]]] = []

        def publish_event(self, *, topic: str, payload: dict[str, Any]) -> dict[str, Any]:
            self.events.append((topic, payload))
            return {"topic": topic, "ok": True}

    bus = _RecordingBus()
    pub = UniBusLifecyclePublisher(bus=bus, ipc_secret="uv-c3-secret-key")
    pub.publish_gate_started(verification_id="v1", correlation_id="c1", artifact_digest="d" * 64)
    assert len(bus.events) == 1
    topic, payload = bus.events[0]
    assert topic == "univerify.gate.started"
    verified = verify_ipc_payload(payload, "uv-c3-secret-key")
    assert verified["verification_id"] == "v1"
    # Tampered signature rejected
    tampered = dict(payload, payload=dict(payload["payload"], artifact_digest="f" * 64))
    assert verify_ipc_payload(tampered, "uv-c3-secret-key") is None

    # C3-ADV-14: UniBus unavailable preserves verification decision and records error
    class _BrokenBus:
        def publish_event(self, **kwargs: Any) -> None:
            raise RuntimeError("UniBus socket offline")

    (tmp_path / "app.py").write_text("x = 1\n", encoding="utf-8")
    digest = compute_workspace_digest(tmp_path)
    adapter = UniGovVerificationAdapter(bus_publisher=UniBusLifecyclePublisher(bus=_BrokenBus()))
    req = VerificationRequest(request_id="req-bus-down", artifact_id="app.py", artifact_digest=digest)
    resp = adapter.verify_request(req, workspace_root=tmp_path, test_command="", execution_required=False)
    assert resp.decision == "PASS"
    assert any("UNIBUS_START_FAILED" in e for e in resp.provenance["bus_errors"])


def test_c3_adv_16_to_19_authority_and_governance_mapping() -> None:
    assert map_decision_to_governance_action("PASS", authorized=True, policy_allows=True) == "ALLOW"
    # C3-ADV-19: PASS is not automatic authorization
    assert map_decision_to_governance_action("PASS", authorized=False, policy_allows=True) == "DENY"
    assert map_decision_to_governance_action("PASS", authorized=True, policy_allows=False) == "DENY"
    # C3-ADV-16..18: FAIL/INCOMPLETE/INVALID never become PASS/ALLOW
    assert map_decision_to_governance_action("FAIL") == "DENY"
    assert map_decision_to_governance_action("INCOMPLETE") == "HOLD"
    assert map_decision_to_governance_action("INVALID") == "ESCALATE"


def test_c3_adv_20_live_end_to_end_pytest_via_unigov_default_executor(tmp_path: Path) -> None:
    if shutil.which("bwrap") is None:
        pytest.skip("bwrap required for live end-to-end test")
    (tmp_path / "app.py").write_text("x = 1\n", encoding="utf-8")
    (tmp_path / "test_e2e.py").write_text("def test_ok():\n    assert 2 + 2 == 4\n", encoding="utf-8")
    conn = _init_task_db(tmp_path, "pytest test_e2e.py")
    verify_and_unlock("T-C3", conn=conn, repo_root=tmp_path)
    assert conn.execute("SELECT status FROM tasks WHERE task_id = 'T-C3'").fetchone()["status"] == "COMPLETED"
    vr = conn.execute("SELECT status, passed, sandbox_backend FROM verification_runs WHERE task_id = 'T-C3'").fetchone()
    assert vr["status"] == "VERIFICATION_PASSED"
    assert vr["passed"] == 1
    assert vr["sandbox_backend"] == "univerify-uniexec-adapter"
