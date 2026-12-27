"""ODE-017: UniBus + UniWatch Operational Integration, Failure & Recovery Suite."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch

import pytest
from typer.testing import CliRunner

from uniforge.cli import app as uniforge_cli_app
from unigov.db import get_db, init_workspace_folders
from unigov.operational_lifecycle import UniBusCoordinator, UniWatchLifecycleMonitor
from unigov.turn_ledger import AgentTurnLedger
from unigov.unified_invocation import (
    CLIInvocationAdapter,
    CapabilityRegistry,
    CapabilitySpec,
    InvocationRequest,
    InvocationStatus,
    PrincipalType,
    UnifiedInvocationDispatcher,
    build_default_dispatcher,
)
from univerify.artifact_verifier import (
    ArtifactExpectation,
    ArtifactOperation,
    ArtifactVerificationVerdict,
    TestExecutionEvidence,
    TrustedExecutionContext,
    TrustedTaskExpectationSpec,
    verify_execution_artifacts,
)


def _init_ws(tmp_path: Path) -> Path:
    ws = tmp_path / "ws"
    ws.mkdir(parents=True, exist_ok=True)
    init_workspace_folders(ws)
    get_db(ws, require_init=False).close()
    (ws / "sample.py").write_text("VALUE = 1\n", encoding="utf-8")
    return ws


def test_01_duplicate_task_submission_blocked_by_unibus_lease(tmp_path: Path) -> None:
    ws = _init_ws(tmp_path)
    disp = build_default_dispatcher(ws)
    assert disp.bus_coordinator is not None
    ok, _ = disp.bus_coordinator.acquire_task_lease(task_id="TASK-DUP-1", owner_agent="other-agent")
    assert ok is True

    res = CLIInvocationAdapter(disp).invoke(
        capability_id="unigov.status",
        task_id="TASK-DUP-1",
        actor_id="cli-operator",
    )
    assert res.status == InvocationStatus.DENIED
    assert res.error is not None
    assert res.error.code == "DUPLICATE_TASK_IN_FLIGHT"


def test_02_duplicate_event_delivery_is_idempotent(tmp_path: Path) -> None:
    ws = _init_ws(tmp_path)
    coord = UniBusCoordinator(ws)
    e1 = coord.publish_lifecycle_event(
        topic="invocation.completed",
        correlation_id="corr-1",
        task_id="t-1",
        invocation_id="inv-1",
        dedup_key="dedup-1",
    )
    e2 = coord.publish_lifecycle_event(
        topic="invocation.completed",
        correlation_id="corr-1",
        task_id="t-1",
        invocation_id="inv-1",
        dedup_key="dedup-1",
    )
    assert e1["published"] is True
    assert e2["published"] is False
    assert e2["duplicate"] is True


def test_03_uniwatch_detects_missing_and_stalled_lifecycle_transitions(tmp_path: Path) -> None:
    ws = _init_ws(tmp_path)
    mon = UniWatchLifecycleMonitor(ws)
    assert "MISSING_LIFECYCLE_OBSERVATIONS" in mon.detect_anomalies(correlation_id="corr-empty")

    mon.observe(
        correlation_id="corr-stall",
        task_id="t-stall",
        execution_id="inv-stall",
        stage="EXECUTION_STARTED",
        severity="INFO",
        message="started",
    )
    assert "STALLED_EXECUTION_WITHOUT_TERMINAL_STATE" in mon.detect_anomalies(correlation_id="corr-stall")

    mon2 = UniWatchLifecycleMonitor(ws)
    mon2.observe(
        correlation_id="corr-unver",
        task_id="t-unver",
        execution_id="inv-unver",
        stage="COMPLETED",
        severity="COMPLETED",
        message="done without verify",
    )
    assert "COMPLETED_WITHOUT_VERIFICATION_OBSERVATION" in mon2.detect_anomalies(correlation_id="corr-unver")


def test_04_unibus_consumer_failure_nacks_then_retries_cleanly(tmp_path: Path) -> None:
    ws = _init_ws(tmp_path)
    coord = UniBusCoordinator(ws)
    pub = coord.publish_lifecycle_event(
        topic="invocation.test",
        correlation_id="corr-nack",
        task_id="t-nack",
        invocation_id="inv-nack",
    )
    assert pub["published"] is True

    nack_res = coord.consume_and_ack(topic="invocation.test", agent_name="worker-1", simulate_failure=True)
    assert nack_res["claimed"] is True
    assert nack_res["nacked"] is True

    ack_res = coord.consume_and_ack(topic="invocation.test", agent_name="worker-2", simulate_failure=False)
    assert ack_res["claimed"] is True
    assert ack_res["resolved"] is True


def test_05_uniwatch_disabled_produces_empty_observations_not_false_healthy(tmp_path: Path) -> None:
    ws = _init_ws(tmp_path)
    reg = CapabilityRegistry()
    reg.register(CapabilitySpec(capability_id="t.ok", handler=lambda _r, _c: {"ok": True}))
    disp = UnifiedInvocationDispatcher(project_root=ws, registry=reg, uniwatch_enabled=False)
    res = CLIInvocationAdapter(disp).invoke(capability_id="t.ok")
    assert res.status == InvocationStatus.COMPLETED
    assert res.watch_observations == []


def test_06_sandbox_startup_failure_emits_watch_failure_and_releases_lease(tmp_path: Path) -> None:
    ws = _init_ws(tmp_path)
    disp = build_default_dispatcher(ws)
    disp.sandbox_backend_factory = lambda _r, _t: (_ for _ in ()).throw(RuntimeError("bwrap down"))
    res = CLIInvocationAdapter(disp).invoke(
        capability_id="unigov.sandbox.inspect",
        parameters={"target_path": "sample.py"},
        task_id="TASK-SBX-FAIL",
    )
    assert res.status == InvocationStatus.FAILED
    assert any(o["severity"] == "FAILURE" for o in res.watch_observations)
    # Lease must be released so a retry can acquire it
    assert disp.bus_coordinator is not None
    ok, _ = disp.bus_coordinator.acquire_task_lease(task_id="TASK-SBX-FAIL", owner_agent="retry-agent")
    assert ok is True


def test_07_workload_timeout_observed_by_uniwatch_and_published_on_unibus(tmp_path: Path) -> None:
    ws = _init_ws(tmp_path)
    reg = CapabilityRegistry()
    reg.register(
        CapabilitySpec(
            capability_id="t.sbx.timeout",
            execution_mode="SANDBOX_REQUIRED",
            timeout_seconds=0.3,
            sandbox_source_builder=lambda _r: "while True:\n    pass\n",
        )
    )
    disp = UnifiedInvocationDispatcher(project_root=ws, registry=reg)
    res = CLIInvocationAdapter(disp).invoke(capability_id="t.sbx.timeout", timeout_seconds=0.3)
    assert res.status == InvocationStatus.TIMED_OUT
    assert any(o["severity"] == "TIMEOUT" for o in res.watch_observations)
    assert any(e["topic"] == "invocation.timed_out" and e["published"] for e in res.bus_events)


def test_08_workload_nonzero_exit_observed_as_failure(tmp_path: Path) -> None:
    ws = _init_ws(tmp_path)
    reg = CapabilityRegistry()
    reg.register(
        CapabilitySpec(
            capability_id="t.sbx.err",
            execution_mode="SANDBOX_REQUIRED",
            sandbox_source_builder=lambda _r: "raise RuntimeError('boom')\n",
        )
    )
    disp = UnifiedInvocationDispatcher(project_root=ws, registry=reg)
    res = CLIInvocationAdapter(disp).invoke(capability_id="t.sbx.err")
    assert res.status == InvocationStatus.FAILED
    assert any(o["severity"] == "FAILURE" for o in res.watch_observations)


def test_09_univerify_rejection_prevents_completion(tmp_path: Path) -> None:
    ws = _init_ws(tmp_path)
    bundle = verify_execution_artifacts(
        verification_id="ver-reject",
        exec_context=TrustedExecutionContext(
            execution_id="exec-1",
            workspace_id="ws",
            workspace_root=str(ws),
            correlation_id="corr-1",
        ),
        task_spec=TrustedTaskExpectationSpec(
            task_id="t-reject",
            authorized_by="policy-1",
            expected_artifacts=[
                ArtifactExpectation(relative_path="missing_file.py", expected_operation=ArtifactOperation.CREATED)
            ],
        ),
        test_evidence=TestExecutionEvidence(
            test_evidence_id="te-1",
            execution_id="exec-1",
            workspace_id="ws",
            producer_id="univerify-test-runner",
            test_command="pytest",
            status="PASS",
            exit_code=0,
            passed_count=1,
            failed_count=0,
            skipped_count=0,
            tested_artifact_digests={},
        ),
    )
    assert bundle.verdict != ArtifactVerificationVerdict.VERIFIED


def test_10_ledger_integrity_failure_blocks_completion(tmp_path: Path) -> None:
    ws = _init_ws(tmp_path)
    disp = build_default_dispatcher(ws)
    with patch.object(AgentTurnLedger, "verify_turn_integrity", return_value=(False, "HASH_MISMATCH")):
        res = CLIInvocationAdapter(disp).invoke(capability_id="unigov.status")
    assert res.status == InvocationStatus.FAILED
    assert res.error is not None
    assert res.error.code == "LEDGER_INTEGRITY_FAILED"


def test_11_retry_after_failure_succeeds_without_duplicate_side_effects(tmp_path: Path) -> None:
    ws = _init_ws(tmp_path)
    calls = {"n": 0}

    def _flaky(_r, _c):
        calls["n"] += 1
        if calls["n"] == 1:
            raise RuntimeError("transient")
        return {"ok": True, "attempt": calls["n"]}

    reg = CapabilityRegistry()
    reg.register(CapabilitySpec(capability_id="t.flaky", handler=_flaky))
    disp = UnifiedInvocationDispatcher(project_root=ws, registry=reg)

    r1 = CLIInvocationAdapter(disp).invoke(
        capability_id="t.flaky",
        task_id="TASK-RETRY-1",
        idempotency_key="retry-k1",
    )
    assert r1.status == InvocationStatus.FAILED

    r2 = CLIInvocationAdapter(disp).invoke(
        capability_id="t.flaky",
        task_id="TASK-RETRY-1",
        idempotency_key="retry-k1",
    )
    assert r2.status == InvocationStatus.COMPLETED
    assert r2.output["attempt"] == 2

    # Idempotent replay does not re-execute
    r3 = CLIInvocationAdapter(disp).invoke(
        capability_id="t.flaky",
        task_id="TASK-RETRY-1",
        idempotency_key="retry-k1",
    )
    assert r3.idempotent_replay is True
    assert calls["n"] == 2


def test_12_cancellation_observed_and_preserves_non_completion(tmp_path: Path) -> None:
    ws = _init_ws(tmp_path)
    disp = build_default_dispatcher(ws)
    req = InvocationRequest(
        origin="CLI",
        capability_id="unigov.status",
        cancelled=True,
        identity={"actor_id": "cli", "claimed_principal_type": PrincipalType.SERVICE_AUTHENTICATED},
    )
    res = disp.dispatch(req)
    assert res.status == InvocationStatus.CANCELLED
    assert any(o["stage"] == "CANCELLED" for o in res.watch_observations)


def test_13_end_to_end_uniretail_lifecycle_all_pillars_connected() -> None:
    uniretail = Path("/media/uniai/UniAi/PROJECTS_MIGRATED/UniRetail")
    khata_rel = "app/src/main/java/com/unicore/uniretail/domain/khata/KhataAgingSummary.kt"
    if not (uniretail / khata_rel).exists():
        pytest.skip("UniRetail KhataAgingSummary.kt not present")

    task_id = "ODE-017-UNIRETAIL-E2E"
    res = CliRunner().invoke(
        uniforge_cli_app,
        [
            "invoke",
            "unigov.sandbox.inspect",
            "--project",
            str(uniretail),
            "--task-id",
            task_id,
            "--context-query",
            "KhataAgingSummary Law ACC-001",
            "--input-json",
            json.dumps({"target_path": khata_rel}),
            "--json",
        ],
    )
    assert res.exit_code == 0, res.output
    data = json.loads(res.stdout)
    assert data["status"] == "COMPLETED"
    assert data["execution_mode_used"] == "SANDBOX_BWRAP"
    assert data["sandbox_evidence"]["backend"] == "LinuxBubblewrapBackend"
    assert data["output"]["pid"] == 2
    assert data["governance_outcome"]["approved"] is True
    assert data["verification_outcome"]["verified"] is True
    assert data["verification_outcome"]["uniwatch_file_audit"]["passed"] is True
    assert data["watch_anomalies"] == []
    assert any(e["topic"] == "invocation.completed" and e["published"] for e in data["bus_events"])
    assert any(o["stage"] == "COMPLETED" for o in data["watch_observations"])

    # Verify AgentTurnLedger integrity
    from unigov.db import _resolve_state_db_file

    ledger_db = _resolve_state_db_file(uniretail).parent / "turn_ledger.db"
    ledger = AgentTurnLedger(ledger_db, workspace_root=uniretail)
    ok, _ = ledger.verify_turn_integrity(data["turn_id"])
    assert ok is True

    # Verify UniVerify artifact bundle independently
    bundle = verify_execution_artifacts(
        verification_id="ver-ode-017-e2e",
        exec_context=TrustedExecutionContext(
            execution_id=data["invocation_id"],
            workspace_id="uniretail-ws",
            workspace_root=str(uniretail),
            correlation_id=data["correlation_id"],
        ),
        task_spec=TrustedTaskExpectationSpec(
            task_id=task_id,
            authorized_by=str(data["governance_outcome"]["decision_id"]),
            expected_artifacts=[
                ArtifactExpectation(relative_path=khata_rel, expected_operation=ArtifactOperation.MODIFIED)
            ],
        ),
        test_evidence=TestExecutionEvidence(
            test_evidence_id="te-ode-017",
            execution_id=data["invocation_id"],
            workspace_id="uniretail-ws",
            producer_id="univerify-test-runner",
            test_command="uniforge invoke unigov.sandbox.inspect",
            status="PASS",
            exit_code=0,
            passed_count=1,
            failed_count=0,
            skipped_count=0,
            tested_artifact_digests={khata_rel: data["output"]["sha256"]},
        ),
    )
    assert bundle.verdict == ArtifactVerificationVerdict.VERIFIED
