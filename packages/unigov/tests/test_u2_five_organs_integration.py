"""Comprehensive integration, governance, and adversarial tests for UniGov 2.1 U2 Five Organs."""

from __future__ import annotations

import sqlite3
import threading
import time
from pathlib import Path
from typing import Any

import pytest
from unibus.bus import UniBus
from unigov.db import compute_task_revision, get_db, init_schema, init_workspace_folders
from unigov.organ_adapters import (
    AutoDeliberationOrganAdapter,
    ReflexiveLearnerOrganAdapter,
    ScreenIntelOrganAdapter,
    VisionAnchorOrganAdapter,
    create_default_organ_registry,
)
from unigov.organ_contracts import (
    MAX_ORGAN_PAYLOAD_BYTES,
    ContractValidationError,
    EvidenceCategory,
    OrganCapabilitySpec,
    OrganInvocationEnvelope,
    OrganLifecycleState,
    OrganRegistrationSpec,
    OrganResponseEnvelope,
    OrganResponseStatus,
    OrganSideEffect,
)
from unigov.organ_orchestrator import GovernedOrganOrchestrator
from unigov.organ_registry import (
    OrganRegistry,
    OrganRegistryError,
    OrganUnavailableError,
)


@pytest.fixture()
def workspace_env(tmp_path: Path):
    """Set up an isolated workspace with UniGov DB, sample files, and UniBus."""
    ws = tmp_path / "workspace"
    ws.mkdir()
    (ws / "pyproject.toml").write_text('[project]\nname = "sample"\n', encoding="utf-8")
    (ws / "src").mkdir()
    (ws / "src" / "app.py").write_text("def hello():\n    return 'world'\n", encoding="utf-8")
    (ws / "README.md").write_text("# Sample Project\n", encoding="utf-8")

    init_workspace_folders(ws)
    conn = get_db(ws, require_init=False)
    init_schema(conn)

    with conn:
        conn.execute(
            """
            INSERT INTO tasks (task_id, level, title, description, status, target_files_json, verify_cmd)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            ("T-U2-1", "TASK", "Sample U2 Task", "Verify five organs", "PENDING", '["src/app.py"]', "pytest"),
        )
    row = conn.execute("SELECT * FROM tasks WHERE task_id = 'T-U2-1'").fetchone()
    task_rev = compute_task_revision(row)

    bus = UniBus(
        db_path=tmp_path / "unibus.db",
        socket_path=tmp_path / "unibus.sock",
    )
    registry = create_default_organ_registry(ws)
    registry.initialize_all()
    orchestrator = GovernedOrganOrchestrator(conn, registry, bus=bus)

    yield {
        "ws": ws,
        "conn": conn,
        "task_id": "T-U2-1",
        "task_rev": task_rev,
        "bus": bus,
        "registry": registry,
        "orchestrator": orchestrator,
    }
    conn.close()


# =============================================================================
# 1. Unit Tests for All 5 Canonical Organs
# =============================================================================


def test_five_organs_individual_invocations(workspace_env: dict[str, Any]) -> None:
    orch: GovernedOrganOrchestrator = workspace_env["orchestrator"]
    task_id = workspace_env["task_id"]
    rev = workspace_env["task_rev"]

    r_carto = orch.invoke(
        OrganInvocationEnvelope(
            organ_id="cartography",
            capability="architecture.scan",
            actor="orchestrator",
            task_id=task_id,
            task_revision=rev,
        )
    )
    assert r_carto.status == OrganResponseStatus.SUCCESS
    assert r_carto.evidence[0].category == EvidenceCategory.OBSERVATION

    r_screen = orch.invoke(
        OrganInvocationEnvelope(
            organ_id="screen_intel",
            capability="screen_intel.scan",
            actor="orchestrator",
            task_id=task_id,
            task_revision=rev,
        )
    )
    assert r_screen.status == OrganResponseStatus.SUCCESS
    assert "screen_count" in r_screen.data

    r_vision = orch.invoke(
        OrganInvocationEnvelope(
            organ_id="vision_anchor",
            capability="vision_anchor.audit",
            actor="orchestrator",
            task_id=task_id,
            task_revision=rev,
        )
    )
    assert r_vision.status == OrganResponseStatus.SUCCESS
    assert r_vision.evidence[0].category == EvidenceCategory.ANALYSIS

    r_delib = orch.invoke(
        OrganInvocationEnvelope(
            organ_id="auto_deliberation",
            capability="deliberation.evaluate_risk",
            actor="orchestrator",
            task_id=task_id,
            task_revision=rev,
            payload={"file_path": "src/app.py", "diff_text": "+x=1", "affected_file_count": 1},
        )
    )
    assert r_delib.status == OrganResponseStatus.SUCCESS
    assert r_delib.evidence[0].category == EvidenceCategory.RECOMMENDATION

    # Record two failures with canonical HMAC authorization token, then synthesize PENDING_APPROVAL rule
    auth_token = orch.issue_authorization_token(
        organ_id="reflexive_learner",
        capability="reflexive.record_failure",
        task_id=task_id,
        task_revision=rev,
        actor="orchestrator",
    )
    for idx in range(2):
        r_rec = orch.invoke(
            OrganInvocationEnvelope(
                organ_id="reflexive_learner",
                capability="reflexive.record_failure",
                actor="orchestrator",
                task_id=task_id,
                task_revision=rev,
                authorization_token=auth_token,
                payload={
                    "category": "TYPE_ERROR",
                    "file_path": "src/app.py",
                    "error_message": f"Null check missing #{idx}",
                },
            )
        )
        assert r_rec.status == OrganResponseStatus.SUCCESS

    r_synth = orch.invoke(
        OrganInvocationEnvelope(
            organ_id="reflexive_learner",
            capability="reflexive.synthesize_rules",
            actor="orchestrator",
            task_id=task_id,
            task_revision=rev,
            payload={"recurrence_threshold": 2},
        )
    )
    assert r_synth.status == OrganResponseStatus.SUCCESS
    for candidate in r_synth.data.get("candidates", []):
        assert candidate["status"] == "PENDING_APPROVAL"


# =============================================================================
# 2. Contract & Version Validation Tests
# =============================================================================


def test_contract_validation_and_bounds() -> None:
    with pytest.raises(ContractValidationError, match="Unsupported contract_version"):
        OrganInvocationEnvelope(
            organ_id="cartography",
            capability="architecture.scan",
            actor="orchestrator",
            task_id="T1",
            task_revision="rev1",
            contract_version="99.0",
        )

    oversized = {"blob": "x" * (MAX_ORGAN_PAYLOAD_BYTES + 100)}
    with pytest.raises(ContractValidationError, match="exceeds MAX_ORGAN_PAYLOAD_BYTES"):
        OrganInvocationEnvelope(
            organ_id="cartography",
            capability="architecture.scan",
            actor="orchestrator",
            task_id="T1",
            task_revision="rev1",
            payload=oversized,
        )

    with pytest.raises(ContractValidationError, match="authorized_by"):
        OrganSideEffect(effect_type="WRITE", target="file.py", mutating=True)

    with pytest.raises(ContractValidationError, match="error_code is required"):
        OrganResponseEnvelope(
            organ_id="cartography",
            capability="architecture.scan",
            status=OrganResponseStatus.FAILED,
            correlation_id="c1",
            idempotency_key="k1",
            task_id="T1",
            task_revision="rev1",
        )

    with pytest.raises(ContractValidationError, match="authority_scope"):
        OrganRegistrationSpec(
            organ_id="rogue",
            display_name="Rogue",
            version="1.0",
            capabilities=(OrganCapabilitySpec("rogue.op", "op"),),
            authority_scope="AUTHORITATIVE_STATE",
        )


# =============================================================================
# 3. Registry Lifecycle, Dependency Cycles & Concurrency Tests
# =============================================================================


class _DummyAdapter:
    def __init__(self, organ_id: str, cap_id: str, deps: tuple[str, ...] = ()) -> None:
        self._spec = OrganRegistrationSpec(
            organ_id=organ_id,
            display_name=organ_id,
            version="1.0.0",
            capabilities=(OrganCapabilitySpec(cap_id, "dummy"),),
            dependencies=deps,
        )
        self.initialized = False

    @property
    def spec(self) -> OrganRegistrationSpec:
        return self._spec

    def initialize(self) -> None:
        self.initialized = True

    def shutdown(self) -> None:
        self.initialized = False

    def health_check(self) -> dict[str, Any]:
        return {"initialized": self.initialized}

    def invoke(self, envelope: OrganInvocationEnvelope) -> OrganResponseEnvelope:
        return OrganResponseEnvelope(
            organ_id=self._spec.organ_id,
            capability=envelope.capability,
            status=OrganResponseStatus.SUCCESS,
            correlation_id=envelope.correlation_id,
            idempotency_key=envelope.idempotency_key,
            task_id=envelope.task_id,
            task_revision=envelope.task_revision,
            data={"ok": True},
        )


def test_registry_duplicates_cycles_and_lifecycle(tmp_path: Path) -> None:
    reg = OrganRegistry()
    a = _DummyAdapter("org_a", "cap.a", deps=("org_b",))
    b = _DummyAdapter("org_b", "cap.b", deps=("org_a",))

    with pytest.raises(OrganRegistryError, match="Unauthorized"):
        reg.register_organ(a, actor="", authorized=False)

    reg.register_organ(a)
    with pytest.raises(OrganRegistryError, match="Duplicate organ_id"):
        reg.register_organ(a)

    dup_cap = _DummyAdapter("org_c", "cap.a")
    with pytest.raises(OrganRegistryError, match="Duplicate capability_id"):
        reg.register_organ(dup_cap)

    reg.register_organ(b)
    with pytest.raises(OrganRegistryError, match="Dependency cycle"):
        reg.initialize_all()

    reg2 = create_default_organ_registry(tmp_path)
    states = reg2.initialize_all()
    assert all(s == OrganLifecycleState.READY for s in states.values())
    assert len(reg2.discover()) == 5

    reg2.shutdown_organ("screen_intel")
    with pytest.raises(OrganUnavailableError):
        reg2.get_adapter("screen_intel", require_ready=True)


def test_registry_thread_safety(workspace_env: dict[str, Any]) -> None:
    reg: OrganRegistry = workspace_env["registry"]
    errors: list[Exception] = []

    def worker() -> None:
        try:
            for _ in range(25):
                found = reg.discover()
                assert len(found) == 5
                snap = reg.health_snapshot()
                assert snap["ready_organs"] == 5
        except Exception as exc:
            errors.append(exc)

    threads = [threading.Thread(target=worker) for _ in range(6)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert not errors


# =============================================================================
# 4. End-to-End 5-Organ Pipeline, UniBus Events & Non-Completion Invariant
# =============================================================================


def test_orchestrate_five_organs_and_unibus_correlation(workspace_env: dict[str, Any]) -> None:
    orch: GovernedOrganOrchestrator = workspace_env["orchestrator"]
    bus: UniBus = workspace_env["bus"]
    conn: sqlite3.Connection = workspace_env["conn"]
    task_id: str = workspace_env["task_id"]

    result = orch.orchestrate_task_intelligence(
        task_id=task_id,
        actor="orchestrator",
        target_file="src/app.py",
        diff_text="+def hello(): pass",
        correlation_id="corr-u2-e2e",
    )

    assert result.pipeline_status == "SUCCESS"
    assert result.failed_organs == ()
    assert set(result.responses.keys()) == {
        "cartography",
        "screen_intel",
        "vision_anchor",
        "auto_deliberation",
        "reflexive_learner",
    }
    assert len(result.evidence) >= 5
    assert result.bus_events_emitted >= 11

    # Verify UniBus received correlated events
    invoked = bus.poll_events(topic="unigov.organ.invoked", limit=50)
    completed = bus.poll_events(topic="unigov.organ.completed", limit=50)
    pipe_done = bus.poll_events(topic="unigov.organ.pipeline_completed", limit=10)
    assert len(invoked) == 5
    assert len(completed) == 5
    assert len(pipe_done) == 1
    assert all(
        ev.get_payload()["correlation_id"] == "corr-u2-e2e"
        for ev in invoked + completed + pipe_done
    )

    # Verify audit_logs persisted for every organ
    audit_count = conn.execute(
        "SELECT COUNT(*) FROM audit_logs WHERE task_id = ? AND check_type LIKE 'ORGAN_%'",
        (task_id,),
    ).fetchone()[0]
    assert audit_count == 5

    # CRITICAL U1/U2 INVARIANT: tasks.status remains untouched ('PENDING')
    status = conn.execute("SELECT status FROM tasks WHERE task_id = ?", (task_id,)).fetchone()[0]
    assert status == "PENDING"


def test_idempotency_and_authorization_gate(workspace_env: dict[str, Any]) -> None:
    orch: GovernedOrganOrchestrator = workspace_env["orchestrator"]
    task_id = workspace_env["task_id"]
    rev = workspace_env["task_rev"]

    # Mutating capability without token -> NEEDS_AUTHORIZATION
    denied = orch.invoke(
        OrganInvocationEnvelope(
            organ_id="reflexive_learner",
            capability="reflexive.record_failure",
            actor="orchestrator",
            task_id=task_id,
            task_revision=rev,
            payload={"file_path": "src/app.py", "error_message": "boom"},
        )
    )
    assert denied.status == OrganResponseStatus.NEEDS_AUTHORIZATION
    assert denied.error_code == "AUTHORIZATION_REQUIRED"

    # Idempotency deduplication
    env = OrganInvocationEnvelope(
        organ_id="cartography",
        capability="architecture.scan",
        actor="orchestrator",
        task_id=task_id,
        task_revision=rev,
        idempotency_key="idem-fixed-1",
    )
    first = orch.invoke(env)
    second = orch.invoke(env)
    assert first.status == OrganResponseStatus.SUCCESS
    assert second is first


# =============================================================================
# 5. Adversarial Security & Failure Isolation Tests
# =============================================================================


def test_adversarial_actor_revision_and_path_traversal(workspace_env: dict[str, Any]) -> None:
    orch: GovernedOrganOrchestrator = workspace_env["orchestrator"]
    task_id = workspace_env["task_id"]
    rev = workspace_env["task_rev"]

    spoofed = orch.invoke(
        OrganInvocationEnvelope(
            organ_id="cartography",
            capability="architecture.scan",
            actor="rogue-untrusted-agent",
            task_id=task_id,
            task_revision=rev,
        )
    )
    assert spoofed.status == OrganResponseStatus.REJECTED
    assert spoofed.error_code == "UNAUTHORIZED_ACTOR"

    stale = orch.invoke(
        OrganInvocationEnvelope(
            organ_id="cartography",
            capability="architecture.scan",
            actor="orchestrator",
            task_id=task_id,
            task_revision="deadbeef-stale",
        )
    )
    assert stale.status == OrganResponseStatus.REJECTED
    assert stale.error_code == "STALE_TASK_REVISION"

    traversal = orch.invoke(
        OrganInvocationEnvelope(
            organ_id="cartography",
            capability="architecture.scan",
            actor="orchestrator",
            task_id=task_id,
            task_revision=rev,
            payload={"target_path": "../../etc/passwd"},
        )
    )
    assert traversal.status == OrganResponseStatus.REJECTED
    assert traversal.error_code == "PATH_CONFINEMENT_VIOLATION"


class _SlowOrBrokenAdapter(_DummyAdapter):
    def __init__(self, mode: str) -> None:
        super().__init__("cartography", "architecture.scan")
        self._mode = mode

    def invoke(self, envelope: OrganInvocationEnvelope) -> OrganResponseEnvelope:
        if self._mode == "timeout":
            time.sleep(0.25)
            return super().invoke(envelope)
        if self._mode == "crash":
            raise RuntimeError("simulated organ crash")
        if self._mode == "malformed":
            bad_envelope: Any = "not-an-envelope"
            return bad_envelope
        return super().invoke(envelope)


@pytest.mark.parametrize(
    ("mode", "expected_status", "expected_code"),
    [
        ("timeout", OrganResponseStatus.TIMEOUT, "ORGAN_TIMEOUT"),
        ("crash", OrganResponseStatus.FAILED, "ORGAN_CRASHED"),
        ("malformed", OrganResponseStatus.FAILED, "MALFORMED_ORGAN_OUTPUT"),
    ],
)
def test_adversarial_timeout_crash_malformed_and_partial_pipeline(
    workspace_env: dict[str, Any],
    mode: str,
    expected_status: OrganResponseStatus,
    expected_code: str,
) -> None:
    ws: Path = workspace_env["ws"]
    conn: sqlite3.Connection = workspace_env["conn"]
    task_id: str = workspace_env["task_id"]
    rev: str = workspace_env["task_rev"]

    reg = OrganRegistry()
    reg.register_organ(_SlowOrBrokenAdapter(mode))
    reg.register_organ(ScreenIntelOrganAdapter(ws))
    reg.register_organ(VisionAnchorOrganAdapter(ws))
    reg.register_organ(AutoDeliberationOrganAdapter(ws))
    reg.register_organ(ReflexiveLearnerOrganAdapter(ws))
    reg.initialize_all()

    orch = GovernedOrganOrchestrator(conn, reg, bus=workspace_env["bus"])
    res = orch.invoke(
        OrganInvocationEnvelope(
            organ_id="cartography",
            capability="architecture.scan",
            actor="orchestrator",
            task_id=task_id,
            task_revision=rev,
            timeout_seconds=0.05,
        )
    )
    assert res.status == expected_status
    assert res.error_code == expected_code

    # If timeout degraded cartography, reset to READY for partial pipeline isolation check
    if mode == "crash":
        pipe = orch.orchestrate_task_intelligence(task_id=task_id, actor="orchestrator")
        assert pipe.pipeline_status == "PARTIAL"
        assert "cartography" in pipe.failed_organs


def test_fail_closed_on_audit_db_and_required_bus_failure(workspace_env: dict[str, Any]) -> None:
    reg: OrganRegistry = workspace_env["registry"]
    task_id: str = workspace_env["task_id"]
    rev: str = workspace_env["task_rev"]
    conn: sqlite3.Connection = workspace_env["conn"]

    class _BrokenBus:
        def publish_event(self, **kwargs: Any) -> None:
            raise OSError("UniBus socket offline")

    # Required bus down -> fail-closed
    orch_strict_bus = GovernedOrganOrchestrator(conn, reg, bus=_BrokenBus(), require_bus=True)
    r_bus = orch_strict_bus.invoke(
        OrganInvocationEnvelope(
            organ_id="cartography",
            capability="architecture.scan",
            actor="orchestrator",
            task_id=task_id,
            task_revision=rev,
        )
    )
    assert r_bus.status == OrganResponseStatus.FAILED
    assert r_bus.error_code == "UNIBUS_PUBLISH_FAILED"

    # Audit DB write failure -> fail-closed (drop audit_logs trigger/table on copy)
    with conn:
        conn.execute("DROP TABLE audit_logs")
    orch_broken_db = GovernedOrganOrchestrator(conn, reg)
    r_db = orch_broken_db.invoke(
        OrganInvocationEnvelope(
            organ_id="cartography",
            capability="architecture.scan",
            actor="orchestrator",
            task_id=task_id,
            task_revision=rev,
        )
    )
    assert r_db.status == OrganResponseStatus.FAILED
    assert r_db.error_code == "AUDIT_PERSISTENCE_FAILED"


def test_canonical_authorization_spoof_and_self_auth_rejection(
    workspace_env: dict[str, Any],
) -> None:
    orch: GovernedOrganOrchestrator = workspace_env["orchestrator"]
    task_id: str = workspace_env["task_id"]
    rev: str = workspace_env["task_rev"]

    # Arbitrary non-HMAC token without active task lease -> rejected
    fake_tok = orch.invoke(
        OrganInvocationEnvelope(
            organ_id="reflexive_learner",
            capability="reflexive.record_failure",
            actor="orchestrator",
            task_id=task_id,
            task_revision=rev,
            authorization_token="arbitrary-fake-token",
            payload={"file_path": "src/app.py", "error_message": "boom"},
        )
    )
    assert fake_tok.status == OrganResponseStatus.REJECTED
    assert fake_tok.error_code == "INVALID_AUTHORIZATION_TOKEN"

    # Payload actor spoofing -> rejected
    spoof_payload = orch.invoke(
        OrganInvocationEnvelope(
            organ_id="cartography",
            capability="architecture.scan",
            actor="orchestrator",
            task_id=task_id,
            task_revision=rev,
            payload={"actor": "human-operator"},
        )
    )
    assert spoof_payload.status == OrganResponseStatus.REJECTED
    assert spoof_payload.error_code == "ACTOR_SPOOF_ATTEMPT"

    # Organ attempting to invoke/authorize itself -> rejected
    self_auth = orch.invoke(
        OrganInvocationEnvelope(
            organ_id="cartography",
            capability="architecture.scan",
            actor="cartography",
            task_id=task_id,
            task_revision=rev,
        )
    )
    assert self_auth.status == OrganResponseStatus.REJECTED
    assert self_auth.error_code == "SELF_AUTHORIZATION_FORBIDDEN"


def test_unibus_dedup_replay_and_malformed_event_handling(workspace_env: dict[str, Any]) -> None:
    orch: GovernedOrganOrchestrator = workspace_env["orchestrator"]
    bus: UniBus = workspace_env["bus"]

    ok1, err1 = orch._emit_bus_event("unigov.organ.test", {"k": "v"}, event_id="evt_replay_1")
    ok2, err2 = orch._emit_bus_event("unigov.organ.test", {"k": "v"}, event_id="evt_replay_1")
    assert ok1 and err1 is None
    assert (not ok2) and err2 is not None
    polled = bus.poll_events(topic="unigov.organ.test", limit=10)
    assert len(polled) == 1

    bad_topic, bad_err = orch._emit_bus_event("   ", {"k": "v"})
    assert not bad_topic and bad_err == "Malformed UniBus topic"

    bad_payload, bad_err2 = orch._emit_bus_event("unigov.organ.test", {"bad": object()})
    assert not bad_payload and "Malformed UniBus payload" in (bad_err2 or "")


def test_lifecycle_init_failure_concurrent_register_and_shutdown_during_orchestration(
    workspace_env: dict[str, Any],
) -> None:
    ws: Path = workspace_env["ws"]
    conn: sqlite3.Connection = workspace_env["conn"]
    task_id: str = workspace_env["task_id"]

    class _FlakyInitAdapter(_DummyAdapter):
        def __init__(self) -> None:
            super().__init__("cartography", "architecture.scan")
            self.attempts = 0

        def initialize(self) -> None:
            self.attempts += 1
            if self.attempts == 1:
                raise RuntimeError("transient init failure")
            super().initialize()

    reg = OrganRegistry()
    flaky = _FlakyInitAdapter()
    reg.register_organ(flaky)
    assert reg.initialize_organ("cartography") == OrganLifecycleState.FAILED
    assert reg.initialize_organ("cartography") == OrganLifecycleState.READY

    # Concurrent registration across threads (unique IDs succeed cleanly)
    reg_conc = OrganRegistry()
    reg_errors: list[Exception] = []

    def reg_worker(idx: int) -> None:
        try:
            reg_conc.register_organ(_DummyAdapter(f"org_{idx}", f"cap.{idx}"))
        except Exception as exc:
            reg_errors.append(exc)

    threads = [threading.Thread(target=reg_worker, args=(i,)) for i in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert not reg_errors
    assert len(reg_conc.discover(include_unavailable=True)) == 8

    # Interrupted / shutdown during orchestration -> PARTIAL, never false SUCCESS
    reg.register_organ(ScreenIntelOrganAdapter(ws))
    reg.register_organ(VisionAnchorOrganAdapter(ws))
    reg.register_organ(AutoDeliberationOrganAdapter(ws))
    reg.register_organ(ReflexiveLearnerOrganAdapter(ws))
    reg.initialize_all()
    reg.shutdown_organ("vision_anchor")

    orch = GovernedOrganOrchestrator(conn, reg, bus=workspace_env["bus"])
    pipe = orch.orchestrate_task_intelligence(task_id=task_id, actor="orchestrator")
    assert pipe.pipeline_status == "PARTIAL"
    assert "vision_anchor" in pipe.failed_organs
    assert pipe.responses["vision_anchor"].status == OrganResponseStatus.UNAVAILABLE

