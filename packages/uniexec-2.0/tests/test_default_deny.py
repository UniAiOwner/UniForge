from uniexec2.models import ExecutionRequest
from uniexec2.policy import DecisionEffect, PolicyBroker, PolicyContext


def test_high_impact_capability_not_in_allowlist_is_denied_even_if_approval_is_present():
    request = ExecutionRequest(
        source="pass",
        actor_id="agent-1",
        task_id="task-1",
        requested_capabilities=frozenset({"workspace.write"}),
    )
    context = PolicyContext(
        actor_id="agent-1",
        task_id="task-1",
        approved_capabilities=frozenset({"workspace.write"}),
    )
    decision = PolicyBroker().evaluate(request, context)
    assert decision.effect is DecisionEffect.DENY
    assert "CAPABILITY_NOT_ALLOWED:workspace.write" in decision.reasons