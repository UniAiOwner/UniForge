from __future__ import annotations

import pytest

from uniexec2.audit import InMemoryAuditSink
from uniexec2.broker import CapabilityBroker, HostAction
from uniexec2.capabilities import CapabilityAuthority, CapabilityError
from uniexec2.models import ExecutionRequest
from uniexec2.policy import DecisionEffect, PolicyDecision


def setup_broker(*, audit=None):
    authority = CapabilityAuthority(b"b" * 32, issuer_id="host")
    request = ExecutionRequest(
        source="",
        actor_id="actor-a",
        task_id="task-a",
        requested_capabilities=frozenset({"workspace.read"}),
    )
    decision = PolicyDecision(
        decision_id="decision-a",
        effect=DecisionEffect.ALLOW,
        policy_version="policy-1",
        granted_capabilities=frozenset({"workspace.read"}),
        actor_id="actor-a",
        task_id="task-a",
    )
    token = authority.issue(
        request,
        decision,
        {"workspace.read": "/workspace/project-a"},
        ttl_seconds=30,
        now=100,
    )[0].to_json()
    calls = []
    action = HostAction(
        action_id="workspace.read_file",
        capability="workspace.read",
        resolve_scope=lambda args: args["scope"],
        handler=lambda args: calls.append(dict(args)) or "file-content",
    )
    broker = CapabilityBroker(authority, [action], audit_sink=audit)
    return authority, broker, token, calls


def dispatch(broker, token, **overrides):
    values = {
        "token": token,
        "actor_id": "actor-a",
        "task_id": "task-a",
        "action_id": "workspace.read_file",
        "arguments": {"scope": "/workspace/project-a", "path": "README.md"},
        "now": 110,
    }
    values.update(overrides)
    return broker.dispatch(**values)


def test_broker_verifies_grant_before_dispatch_and_audits():
    audit = InMemoryAuditSink()
    _, broker, token, calls = setup_broker(audit=audit)
    assert dispatch(broker, token) == "file-content"
    assert len(calls) == 1
    records = audit.snapshot()
    assert [record.outcome for record in records] == ["AUTHORIZED", "COMPLETED"]
    assert all(record.event_type == "HOST_ACTION" for record in records)


@pytest.mark.parametrize(
    "overrides",
    [
        {"actor_id": "attacker"},
        {"task_id": "other-task"},
        {"arguments": {"scope": "/workspace/other-project", "path": "README.md"}},
        {"now": 130},
    ],
)
def test_broker_never_dispatches_invalid_or_expired_grants(overrides):
    audit = InMemoryAuditSink()
    _, broker, token, calls = setup_broker(audit=audit)
    with pytest.raises(CapabilityError):
        dispatch(broker, token, **overrides)
    assert calls == []
    assert audit.snapshot()[-1].outcome == "DENIED"


def test_broker_rejects_revoked_grant_before_dispatch():
    authority, broker, token, calls = setup_broker()
    grant = authority.verify(
        token,
        actor_id="actor-a",
        task_id="task-a",
        capability="workspace.read",
        scope="/workspace/project-a",
        now=110,
    )
    authority.revoke(grant.grant_id)
    with pytest.raises(CapabilityError, match="revoked"):
        dispatch(broker, token)
    assert calls == []


def test_unknown_action_never_dispatches():
    _, broker, token, calls = setup_broker()
    with pytest.raises(CapabilityError, match="not registered"):
        dispatch(broker, token, action_id="host.root")
    assert calls == []


def test_duplicate_action_registration_is_rejected():
    action = HostAction("workspace.read_file", "workspace.read", lambda args: "/", lambda args: None)
    authority = CapabilityAuthority(b"b" * 32, issuer_id="host")
    with pytest.raises(ValueError, match="duplicate"):
        CapabilityBroker(authority, [action, action])


def test_audit_failure_blocks_host_action_dispatch():
    class BrokenAudit:
        def append(self, record):
            raise OSError("audit unavailable")

    _, broker, token, calls = setup_broker(audit=BrokenAudit())
    with pytest.raises(OSError, match="audit unavailable"):
        dispatch(broker, token)
    assert calls == []



def test_nested_arguments_are_frozen_before_handler():
    authority, broker, token, calls = setup_broker()
    original = {"scope": "/workspace/project-a", "metadata": {"labels": ["safe"]}}
    action = HostAction(
        action_id="workspace.read_file",
        capability="workspace.read",
        resolve_scope=lambda args: args["scope"],
        handler=lambda args: args["metadata"]["labels"].append("mutated"),
    )
    broker = CapabilityBroker(authority, [action])
    with pytest.raises(AttributeError):
        dispatch(broker, token, arguments=original)
    assert original["metadata"]["labels"] == ["safe"]
    assert calls == []


def test_scope_resolver_failure_is_denied_and_never_dispatches():
    authority, _, token, calls = setup_broker()
    action = HostAction(
        action_id="workspace.read_file",
        capability="workspace.read",
        resolve_scope=lambda args: (_ for _ in ()).throw(KeyError("scope")),
        handler=lambda args: calls.append(args),
    )
    broker = CapabilityBroker(authority, [action])
    with pytest.raises(CapabilityError, match="scope resolution failed"):
        dispatch(broker, token)
    assert calls == []
