from __future__ import annotations

import pytest

from uniexec2.audit import InMemoryAuditSink
from uniexec2.broker import CapabilityBroker, HostAction
from uniexec2.capabilities import CapabilityAuthority, CapabilityError
from uniexec2.models import ExecutionRequest
from uniexec2.policy import DecisionEffect, PolicyDecision
from uniexec2.session import ExecutionSessionManager, ExecutionSessionState


def setup_session(*, capabilities=frozenset({"workspace.read"})):
    authority = CapabilityAuthority(b"s" * 32, issuer_id="uniexec-host")
    audit = InMemoryAuditSink()
    calls = []
    broker = CapabilityBroker(
        authority,
        [
            HostAction(
                action_id="workspace.read_file",
                capability="workspace.read",
                resolve_scope=lambda args: args["scope"],
                handler=lambda args: calls.append(dict(args)) or "contents",
            )
        ],
        audit_sink=audit,
    )
    request = ExecutionRequest(
        source="pass",
        actor_id="agent-1",
        task_id="task-1",
        requested_capabilities=capabilities,
    )
    decision = PolicyDecision(
        decision_id="decision-1",
        effect=DecisionEffect.ALLOW,
        policy_version="policy-test",
        granted_capabilities=capabilities,
        actor_id="agent-1",
        task_id="task-1",
    )
    manager = ExecutionSessionManager(
        authority=authority,
        broker=broker,
        audit_sink=audit,
        grant_ttl_seconds=30,
    )
    scopes = {capability: "/workspace/project-a" for capability in capabilities}
    session = manager.open(request, decision, scopes, now=100)
    return authority, audit, broker, calls, session


def test_session_must_be_activated_before_dispatch():
    _, _, _, calls, session = setup_session()
    assert session.state is ExecutionSessionState.CREATED
    with pytest.raises(CapabilityError, match="not active"):
        session.dispatch(
            "workspace.read_file",
            {"scope": "/workspace/project-a"},
            now=110,
        )
    assert calls == []


def test_active_session_dispatches_with_bound_identity_and_audit_context():
    _, audit, _, calls, session = setup_session()
    session.activate()

    result = session.dispatch(
        "workspace.read_file",
        {"scope": "/workspace/project-a"},
        now=110,
    )

    assert result == "contents"
    assert calls == [{"scope": "/workspace/project-a"}]
    host_action = [record for record in audit.snapshot() if record.event_type == "HOST_ACTION"]
    assert [record.outcome for record in host_action] == ["AUTHORIZED", "COMPLETED"]
    assert all(record.details["session_id"] == session.session_id for record in host_action)
    assert all(record.actor_id == "agent-1" and record.task_id == "task-1" for record in host_action)


def test_session_cannot_dispatch_capability_it_does_not_hold():
    _, _, _, calls, session = setup_session(capabilities=frozenset())
    session.activate()
    with pytest.raises(CapabilityError, match="does not hold"):
        session.dispatch(
            "workspace.read_file",
            {"scope": "/workspace/project-a"},
            now=110,
        )
    assert calls == []


def test_close_revokes_grants_and_prevents_future_dispatch():
    _, audit, _, calls, session = setup_session()
    session.activate()
    session.close()

    assert session.state is ExecutionSessionState.CLOSED
    with pytest.raises(CapabilityError, match="not active"):
        session.dispatch(
            "workspace.read_file",
            {"scope": "/workspace/project-a"},
            now=110,
        )
    assert calls == []
    outcomes = [record.outcome for record in audit.snapshot() if record.event_type == "EXECUTION_SESSION"]
    assert outcomes == ["SESSION_OPENED", "SESSION_ACTIVATED", "SESSION_CLOSED"]


def test_session_close_is_idempotent_and_revokes_the_signed_grant():
    authority, audit, _, _, session = setup_session()
    grant = session._grants["workspace.read"]
    session.close()
    session.close()
    closed = [
        record for record in audit.snapshot()
        if record.event_type == "EXECUTION_SESSION" and record.outcome == "SESSION_CLOSED"
    ]
    assert len(closed) == 1
    with pytest.raises(CapabilityError, match="revoked"):
        authority.verify(
            grant.to_json(),
            actor_id=session.actor_id,
            task_id=session.task_id,
            capability="workspace.read",
            scope="/workspace/project-a",
            now=110,
        )


def test_session_identity_properties_are_read_only():
    _, _, _, _, session = setup_session()
    with pytest.raises(AttributeError):
        session.actor_id = "attacker"
    with pytest.raises(AttributeError):
        session.task_id = "other-task"
    with pytest.raises(AttributeError):
        session.session_id = "forged-session"


def test_session_context_manager_activates_and_closes():
    _, _, _, calls, session = setup_session()
    with session as active:
        assert active.state is ExecutionSessionState.ACTIVE
        assert active.dispatch(
            "workspace.read_file",
            {"scope": "/workspace/project-a"},
            now=110,
        ) == "contents"
    assert session.state is ExecutionSessionState.CLOSED
    assert len(calls) == 1


def test_session_manager_rejects_non_allow_decision():
    authority = CapabilityAuthority(b"x" * 32, issuer_id="host")
    audit = InMemoryAuditSink()
    broker = CapabilityBroker(authority, [], audit_sink=audit)
    manager = ExecutionSessionManager(authority=authority, broker=broker, audit_sink=audit)
    request = ExecutionRequest(source="pass", actor_id="agent", task_id="task")
    denied = PolicyDecision(
        decision_id="denied",
        effect=DecisionEffect.DENY,
        policy_version="policy-test",
        actor_id="agent",
        task_id="task",
    )
    with pytest.raises(CapabilityError, match="ALLOW"):
        manager.open(request, denied, {})
    assert audit.snapshot() == ()


def test_session_manager_rejects_broker_with_different_authority():
    authority = CapabilityAuthority(b"a" * 32, issuer_id="host-a")
    other_authority = CapabilityAuthority(b"b" * 32, issuer_id="host-b")
    audit = InMemoryAuditSink()
    broker = CapabilityBroker(authority, [], audit_sink=audit)
    with pytest.raises(ValueError, match="share authority and audit sink"):
        ExecutionSessionManager(
            authority=other_authority,
            broker=broker,
            audit_sink=audit,
        )


def test_session_manager_rejects_broker_without_shared_audit_sink():
    authority = CapabilityAuthority(b"a" * 32, issuer_id="host-a")
    audit = InMemoryAuditSink()
    broker = CapabilityBroker(authority, [])
    with pytest.raises(ValueError, match="share authority and audit sink"):
        ExecutionSessionManager(authority=authority, broker=broker, audit_sink=audit)
