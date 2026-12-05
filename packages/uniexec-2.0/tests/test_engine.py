from uniexec2.audit import SQLiteAuditSink
from uniexec2.backend import BackendResult
from uniexec2.engine import UniExecEngine
from uniexec2.models import ExecutionRequest, ExecutionStatus
from uniexec2.policy import ExecutionPolicy, PolicyBroker, PolicyContext


def req(**overrides):
    values = {"source": "result = 42", "actor_id": "agent-a", "task_id": "task-1"}
    values.update(overrides)
    return ExecutionRequest(**values)


def ctx(**overrides):
    values = {"actor_id": "agent-a", "task_id": "task-1"}
    values.update(overrides)
    return PolicyContext(**values)


class FakeBackend:
    security_profile = "test-only-fake-backend"

    def __init__(self, result=None, error=None):
        self.result = result or BackendResult(stdout="ok", value=42, duration_ms=1.2)
        self.error = error
        self.called = False

    def execute(self, request):
        self.called = True
        if self.error:
            raise self.error
        return self.result


def test_engine_without_backend_fails_closed():
    engine = UniExecEngine()
    result = engine.execute(req(), ctx())
    assert result.status is ExecutionStatus.BLOCKED
    assert result.error_code == "NO_VERIFIED_BACKEND"
    assert len(engine.audit_sink.snapshot()) == 1


def test_denied_policy_never_calls_backend():
    backend = FakeBackend()
    engine = UniExecEngine(backend=backend)
    result = engine.execute(req(requested_capabilities=frozenset({"host.root"})), ctx())
    assert result.status is ExecutionStatus.BLOCKED
    assert backend.called is False


def test_engine_invokes_backend_after_policy_allows_request():
    backend = FakeBackend()
    engine = UniExecEngine(backend=backend)
    result = engine.execute(req(), ctx())
    assert result.status is ExecutionStatus.SUCCESS
    assert result.value == 42
    assert backend.called is True
    assert len(engine.audit_sink.snapshot()) == 1


def test_engine_converts_timeout_to_typed_result():
    backend = FakeBackend(error=TimeoutError())
    engine = UniExecEngine(backend=backend)
    result = engine.execute(req(), ctx())
    assert result.status is ExecutionStatus.TIMEOUT
    assert result.error_code == "EXECUTION_TIMEOUT"


def test_engine_does_not_leak_backend_exception_details():
    backend = FakeBackend(error=RuntimeError("sensitive host path"))
    engine = UniExecEngine(backend=backend)
    result = engine.execute(req(), ctx())
    assert result.status is ExecutionStatus.ERROR
    assert "sensitive host path" not in (result.error_message or "")


def test_policy_requires_approval_before_backend_invocation():
    backend = FakeBackend()
    broker = PolicyBroker(ExecutionPolicy(require_approval_for_execution=True))
    engine = UniExecEngine(policy_broker=broker, backend=backend)
    result = engine.execute(req(), ctx())
    assert result.status is ExecutionStatus.BLOCKED
    assert backend.called is False

def test_engine_rejects_malformed_backend_result():
    backend = FakeBackend(result=object())
    engine = UniExecEngine(backend=backend)
    result = engine.execute(req(), ctx())
    assert result.status is ExecutionStatus.ERROR
    assert result.error_code == "BACKEND_ERROR"

def test_engine_can_use_durable_sqlite_audit_sink(tmp_path):
    audit = SQLiteAuditSink(str(tmp_path / "engine-audit.sqlite3"), b"z" * 32)
    engine = UniExecEngine(audit_sink=audit)
    result = engine.execute(req(), ctx())
    assert result.status is ExecutionStatus.BLOCKED
    assert audit.verify_chain()
    records = audit.snapshot()
    assert len(records) == 1
    assert records[0].outcome == "NO_VERIFIED_BACKEND"
    audit.close()


def test_engine_opens_activates_and_closes_session_around_backend():
    from uniexec2.audit import InMemoryAuditSink
    from uniexec2.broker import CapabilityBroker
    from uniexec2.capabilities import CapabilityAuthority
    from uniexec2.session import ExecutionSessionManager

    audit = InMemoryAuditSink()
    authority = CapabilityAuthority(b"k" * 32, issuer_id="uniexec-test")
    broker = CapabilityBroker(authority, [], audit_sink=audit)
    manager = ExecutionSessionManager(
        authority=authority,
        broker=broker,
        audit_sink=audit,
    )
    backend = FakeBackend()
    engine = UniExecEngine(backend=backend, audit_sink=audit, session_manager=manager)

    result = engine.execute(req(), ctx(), scope_by_capability={})

    assert result.status is ExecutionStatus.SUCCESS
    session_events = [
        record.outcome for record in audit.snapshot()
        if record.event_type == "EXECUTION_SESSION"
    ]
    assert session_events == ["SESSION_OPENED", "SESSION_ACTIVATED", "SESSION_CLOSED"]
    assert audit.snapshot()[-1].outcome == "SUCCESS"


def test_engine_does_not_start_backend_when_session_activation_audit_fails():
    from uniexec2.audit import InMemoryAuditSink
    from uniexec2.broker import CapabilityBroker
    from uniexec2.capabilities import CapabilityAuthority
    from uniexec2.session import ExecutionSessionManager

    class FailingActivationAudit(InMemoryAuditSink):
        def append(self, record):
            if record.event_type == "EXECUTION_SESSION" and record.outcome == "SESSION_ACTIVATED":
                raise OSError("audit unavailable")
            super().append(record)

    audit = FailingActivationAudit()
    authority = CapabilityAuthority(b"m" * 32, issuer_id="uniexec-test")
    broker = CapabilityBroker(authority, [], audit_sink=audit)
    manager = ExecutionSessionManager(
        authority=authority,
        broker=broker,
        audit_sink=audit,
    )
    backend = FakeBackend()
    engine = UniExecEngine(backend=backend, audit_sink=audit, session_manager=manager)

    result = engine.execute(req(), ctx(), scope_by_capability={})

    assert result.status is ExecutionStatus.ERROR
    assert result.error_code == "SESSION_START_FAILED"
    assert backend.called is False


def test_engine_rejects_session_manager_with_different_audit_sink():
    from uniexec2.audit import InMemoryAuditSink
    from uniexec2.broker import CapabilityBroker
    from uniexec2.capabilities import CapabilityAuthority
    from uniexec2.session import ExecutionSessionManager

    authority = CapabilityAuthority(b"n" * 32, issuer_id="uniexec-test")
    manager_audit = InMemoryAuditSink()
    engine_audit = InMemoryAuditSink()
    broker = CapabilityBroker(authority, [], audit_sink=manager_audit)
    manager = ExecutionSessionManager(
        authority=authority,
        broker=broker,
        audit_sink=manager_audit,
    )

    import pytest
    with pytest.raises(ValueError, match="same audit sink"):
        UniExecEngine(audit_sink=engine_audit, session_manager=manager)


def test_engine_requires_session_manager_for_granted_capabilities():
    policy = ExecutionPolicy(allowed_capabilities=frozenset({"workspace.read"}))
    backend = FakeBackend()
    engine = UniExecEngine(policy_broker=PolicyBroker(policy), backend=backend)
    request = req(requested_capabilities=frozenset({"workspace.read"}))

    result = engine.execute(request, ctx())

    assert result.status is ExecutionStatus.BLOCKED
    assert result.error_code == "SESSION_MANAGER_REQUIRED"
    assert backend.called is False
