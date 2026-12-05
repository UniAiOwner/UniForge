from uniexec2.models import ExecutionRequest
from uniexec2.policy import DecisionEffect, ExecutionPolicy, PolicyBroker, PolicyContext


def request(**overrides):
    values = {"source": "result = 42", "actor_id": "agent-a", "task_id": "task-1"}
    values.update(overrides)
    return ExecutionRequest(**values)


def context(**overrides):
    values = {"actor_id": "agent-a", "task_id": "task-1"}
    values.update(overrides)
    return PolicyContext(**values)


def test_default_policy_denies_unknown_capability():
    decision = PolicyBroker().evaluate(request(requested_capabilities=frozenset({"host.root"})), context())
    assert decision.effect is DecisionEffect.DENY
    assert not decision.granted_capabilities


def test_default_policy_allows_request_with_no_extra_capabilities():
    decision = PolicyBroker().evaluate(request(), context())
    assert decision.effect is DecisionEffect.ALLOW


def test_high_impact_capability_requires_human_approval():
    broker = PolicyBroker(ExecutionPolicy(allowed_capabilities=frozenset({"workspace.write"})))
    decision = broker.evaluate(
        request(requested_capabilities=frozenset({"workspace.write"})), context()
    )
    assert decision.effect is DecisionEffect.REQUIRE_APPROVAL
    assert not decision.granted_capabilities


def test_approved_high_impact_capability_is_granted_when_policy_allows_it():
    policy = ExecutionPolicy(allowed_capabilities=frozenset({"workspace.write"}))
    broker = PolicyBroker(policy)
    ctx = context(approved_capabilities=frozenset({"workspace.write"}))
    decision = broker.evaluate(request(requested_capabilities=frozenset({"workspace.write"})), ctx)
    assert decision.effect is DecisionEffect.ALLOW
    assert decision.granted_capabilities == frozenset({"workspace.write"})


def test_actor_identity_must_match_context():
    decision = PolicyBroker().evaluate(request(), context(actor_id="other-agent"))
    assert decision.effect is DecisionEffect.DENY
    assert "ACTOR_IDENTITY_MISMATCH" in decision.reasons


def test_task_identity_must_match_context():
    decision = PolicyBroker().evaluate(request(), context(task_id="other-task"))
    assert decision.effect is DecisionEffect.DENY
    assert "TASK_IDENTITY_MISMATCH" in decision.reasons


def test_timeout_above_policy_limit_is_denied():
    decision = PolicyBroker().evaluate(request(timeout_seconds=11), context())
    assert decision.effect is DecisionEffect.DENY
    assert "TIMEOUT_POLICY_VIOLATION" in decision.reasons


def test_source_size_is_bounded():
    policy = ExecutionPolicy(max_source_bytes=4)
    decision = PolicyBroker(policy).evaluate(request(source="12345"), context())
    assert decision.effect is DecisionEffect.DENY
    assert "SOURCE_SIZE_LIMIT_EXCEEDED" in decision.reasons


def test_execution_approval_can_be_required_by_policy():
    broker = PolicyBroker(ExecutionPolicy(require_approval_for_execution=True))
    decision = broker.evaluate(request(), context())
    assert decision.effect is DecisionEffect.REQUIRE_APPROVAL


def test_policy_denies_mixed_approval_and_policy_violation():
    decision = PolicyBroker().evaluate(
        request(timeout_seconds=100, requested_capabilities=frozenset({"workspace.write"})), context()
    )
    assert decision.effect is DecisionEffect.DENY

def test_nan_timeout_is_denied():
    decision = PolicyBroker().evaluate(request(timeout_seconds=float("nan")), context())
    assert decision.effect is DecisionEffect.DENY
    assert "TIMEOUT_POLICY_VIOLATION" in decision.reasons


def test_zero_request_source_limit_is_denied():
    decision = PolicyBroker().evaluate(request(max_source_bytes=0), context())
    assert decision.effect is DecisionEffect.DENY
    assert "SOURCE_SIZE_LIMIT_INVALID" in decision.reasons


def test_invalid_utf8_surrogate_source_is_denied():
    decision = PolicyBroker().evaluate(request(source="\ud800"), context())
    assert decision.effect is DecisionEffect.DENY
    assert "SOURCE_ENCODING_INVALID" in decision.reasons

def test_malformed_approval_context_is_denied():
    decision = PolicyBroker().evaluate(request(), context(approved_capabilities=["workspace.write"]))
    assert decision.effect is DecisionEffect.DENY
    assert "APPROVAL_CONTEXT_INVALID" in decision.reasons


def test_non_numeric_timeout_is_denied():
    decision = PolicyBroker().evaluate(request(timeout_seconds="fast"), context())
    assert decision.effect is DecisionEffect.DENY
    assert "TIMEOUT_POLICY_VIOLATION" in decision.reasons

def test_allowed_decision_is_bound_to_actor_and_task() -> None:
    decision = PolicyBroker().evaluate(request(), context())
    assert decision.effect is DecisionEffect.ALLOW
    assert decision.actor_id == "agent-a"
    assert decision.task_id == "task-1"
