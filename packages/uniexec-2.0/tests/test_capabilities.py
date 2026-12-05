from __future__ import annotations

import json

import pytest

from uniexec2.capabilities import CapabilityAuthority, CapabilityError
from uniexec2.models import ExecutionRequest
from uniexec2.policy import DecisionEffect, PolicyDecision


def make_request() -> ExecutionRequest:
    return ExecutionRequest(
        source="print('safe')",
        actor_id="actor-7",
        task_id="task-42",
        requested_capabilities=frozenset({"workspace.read"}),
    )


def make_decision() -> PolicyDecision:
    return PolicyDecision(
        decision_id="decision-9",
        effect=DecisionEffect.ALLOW,
        policy_version="policy-test-1",
        granted_capabilities=frozenset({"workspace.read"}),
        actor_id="actor-7",
        task_id="task-42",
    )


def authority() -> CapabilityAuthority:
    return CapabilityAuthority(b"k" * 32, issuer_id="uniexec-host")


def test_issue_and_verify_binds_actor_task_capability_and_scope() -> None:
    signer = authority()
    grants = signer.issue(
        make_request(),
        make_decision(),
        {"workspace.read": "/workspace/task-42/readonly"},
        ttl_seconds=20,
        now=1_000,
    )
    assert len(grants) == 1
    verified = signer.verify(
        grants[0].to_json(),
        actor_id="actor-7",
        task_id="task-42",
        capability="workspace.read",
        scope="/workspace/task-42/readonly",
        now=1_010,
    )
    assert verified == grants[0]
    assert verified.policy_version == "policy-test-1"


def test_issue_rejects_non_allow_decision() -> None:
    denied = PolicyDecision(
        decision_id="decision-deny",
        effect=DecisionEffect.DENY,
        policy_version="policy-test-1",
    )
    with pytest.raises(CapabilityError, match="ALLOW"):
        authority().issue(make_request(), denied, {"workspace.read": "/workspace"})


def test_issue_requires_exact_scope_for_every_grant() -> None:
    with pytest.raises(CapabilityError, match="explicit scope"):
        authority().issue(make_request(), make_decision(), {})


def test_issue_rejects_grant_not_requested() -> None:
    request = make_request()
    decision = PolicyDecision(
        decision_id="decision-extra",
        effect=DecisionEffect.ALLOW,
        policy_version="policy-test-1",
        granted_capabilities=frozenset({"workspace.write"}),
        actor_id="actor-7",
        task_id="task-42",
    )
    with pytest.raises(CapabilityError, match="not requested"):
        authority().issue(request, decision, {"workspace.write": "/workspace"})


def test_verify_rejects_tampered_scope() -> None:
    signer = authority()
    grant = signer.issue(
        make_request(),
        make_decision(),
        {"workspace.read": "/workspace/task-42/readonly"},
        now=1_000,
    )[0]
    document = json.loads(grant.to_json())
    document["scope"] = "/workspace/other-task"
    with pytest.raises(CapabilityError, match="signature"):
        signer.verify(
            json.dumps(document),
            actor_id="actor-7",
            task_id="task-42",
            capability="workspace.read",
            scope="/workspace/other-task",
            now=1_001,
        )


def test_verify_rejects_actor_task_and_capability_mismatch() -> None:
    signer = authority()
    token = signer.issue(
        make_request(),
        make_decision(),
        {"workspace.read": "/workspace/task-42/readonly"},
        now=1_000,
    )[0].to_json()
    with pytest.raises(CapabilityError, match="subject or scope"):
        signer.verify(
            token,
            actor_id="different-actor",
            task_id="task-42",
            capability="workspace.read",
            scope="/workspace/task-42/readonly",
            now=1_001,
        )


def test_verify_rejects_expired_token() -> None:
    signer = authority()
    token = signer.issue(
        make_request(),
        make_decision(),
        {"workspace.read": "/workspace/task-42/readonly"},
        ttl_seconds=5,
        now=1_000,
    )[0].to_json()
    with pytest.raises(CapabilityError, match="not currently valid"):
        signer.verify(
            token,
            actor_id="actor-7",
            task_id="task-42",
            capability="workspace.read",
            scope="/workspace/task-42/readonly",
            now=1_005,
        )


def test_authority_rejects_short_signing_key() -> None:
    with pytest.raises(ValueError, match="32 bytes"):
        CapabilityAuthority(b"short", issuer_id="host")


def test_authority_rejects_ttl_above_maximum() -> None:
    with pytest.raises(CapabilityError, match="TTL"):
        authority().issue(
            make_request(),
            make_decision(),
            {"workspace.read": "/workspace/task-42/readonly"},
            ttl_seconds=301,
            now=1_000,
        )


def test_revoked_grant_is_rejected() -> None:
    signer = authority()
    grant = signer.issue(
        make_request(),
        make_decision(),
        {"workspace.read": "/workspace/task-42/readonly"},
        now=1_000,
    )[0]
    signer.revoke(grant.grant_id)
    with pytest.raises(CapabilityError, match="revoked"):
        signer.verify(
            grant.to_json(),
            actor_id="actor-7",
            task_id="task-42",
            capability="workspace.read",
            scope="/workspace/task-42/readonly",
            now=1_001,
        )


def test_verify_rejects_duplicate_json_fields() -> None:
    signer = authority()
    grant = signer.issue(
        make_request(),
        make_decision(),
        {"workspace.read": "/workspace/task-42/readonly"},
        now=1_000,
    )[0]
    token = grant.to_json().replace(
        '"actor_id":"actor-7"',
        '"actor_id":"actor-7","actor_id":"attacker"',
    )
    with pytest.raises(CapabilityError, match="duplicate"):
        signer.verify(
            token,
            actor_id="actor-7",
            task_id="task-42",
            capability="workspace.read",
            scope="/workspace/task-42/readonly",
            now=1_001,
        )


def test_issue_rejects_decision_bound_to_another_task() -> None:
    mismatched = PolicyDecision(
        decision_id="decision-other-task",
        effect=DecisionEffect.ALLOW,
        policy_version="policy-test-1",
        granted_capabilities=frozenset({"workspace.read"}),
        actor_id="actor-7",
        task_id="another-task",
    )
    with pytest.raises(CapabilityError, match="actor/task binding"):
        authority().issue(
            make_request(),
            mismatched,
            {"workspace.read": "/workspace/task-42/readonly"},
        )
