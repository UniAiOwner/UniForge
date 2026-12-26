"""Tests for Cedar Policy-as-Code adapter and FastMCP + DBOS middleware pipeline."""

from pathlib import Path

from unigov.cedar_policy import (
    AuthorizationRequest,
    PolicyEffect,
    PolicyRule,
    evaluate_tool_authorization,
    probe_cedar_engine,
)
from unigov.invocation_middleware import (
    InvocationContext,
    InvocationMiddlewarePipeline,
    StepCheckpointStore,
)


def test_cedar_forbid_overrides_permit_and_default_deny() -> None:
    probe = probe_cedar_engine()
    assert probe.mode in {"cedarpy", "deterministic_python_fallback"}

    rules = [
        PolicyRule(rule_id="allow-read", effect=PolicyEffect.PERMIT, actions=["read_*"]),
        PolicyRule(rule_id="forbid-secrets", effect=PolicyEffect.FORBID, resources=["*.env"]),
    ]

    ok = evaluate_tool_authorization(
        AuthorizationRequest(principal="agent-1", action="read_file", resource="src/app.py"),
        rules,
    )
    assert ok.allowed is True

    denied_forbid = evaluate_tool_authorization(
        AuthorizationRequest(principal="agent-1", action="read_file", resource=".env"),
        rules,
    )
    assert denied_forbid.allowed is False
    assert "FORBID_OVERRIDE" in denied_forbid.reason

    denied_default = evaluate_tool_authorization(
        AuthorizationRequest(principal="agent-1", action="write_file", resource="src/app.py"),
        rules,
    )
    assert denied_default.allowed is False
    assert denied_default.reason == "DEFAULT_DENY_NO_MATCHING_PERMIT"


def test_middleware_pipeline_policy_gate_and_checkpoint_resume(tmp_path: Path) -> None:
    store = StepCheckpointStore(tmp_path / "state.db")
    rules = [
        PolicyRule(
            rule_id="allow-verified",
            effect=PolicyEffect.PERMIT,
            actions=["run_step"],
            required_context={"approved": True},
        )
    ]
    pipeline = InvocationMiddlewarePipeline(policy_rules=rules, checkpoint_store=store)

    calls = 0

    def _handler(ctx: InvocationContext) -> dict:
        nonlocal calls
        calls += 1
        return {"ok": True, "step": ctx.step_key}

    blocked = pipeline.execute(
        InvocationContext(
            principal="agent-1",
            action="run_step",
            resource="repo",
            auth_context={"approved": False},
            workflow_id="wf-1",
            step_key="step-1",
        ),
        _handler,
    )
    assert blocked.allowed is False
    assert calls == 0

    first = pipeline.execute(
        InvocationContext(
            principal="agent-1",
            action="run_step",
            resource="repo",
            auth_context={"approved": True},
            workflow_id="wf-1",
            step_key="step-1",
        ),
        _handler,
    )
    assert first.allowed is True
    assert first.from_checkpoint is False
    assert calls == 1

    resumed = pipeline.execute(
        InvocationContext(
            principal="agent-1",
            action="run_step",
            resource="repo",
            auth_context={"approved": True},
            workflow_id="wf-1",
            step_key="step-1",
        ),
        _handler,
    )
    assert resumed.allowed is True
    assert resumed.from_checkpoint is True
    assert resumed.result == {"ok": True, "step": "step-1"}
    assert calls == 1


def test_middleware_fail_closed_unconfigured_and_none_checkpoint(tmp_path: Path) -> None:
    store = StepCheckpointStore(tmp_path / "state.db")

    # Fail-closed by default when no policy rules are configured
    closed_pipeline = InvocationMiddlewarePipeline(checkpoint_store=store)
    calls = 0

    def _none_handler(ctx: InvocationContext) -> None:
        nonlocal calls
        calls += 1
        return None

    denied = closed_pipeline.execute(
        InvocationContext(
            principal="agent-1",
            action="noop",
            resource="repo",
            workflow_id="wf-none",
            step_key="step-none",
        ),
        _none_handler,
    )
    assert denied.allowed is False
    assert denied.error == "POLICY_DENIED:NO_POLICY_CONFIGURED"
    assert calls == 0

    # Opt-in allow_unconfigured=True + _MISSING sentinel caches legitimate None result
    open_pipeline = InvocationMiddlewarePipeline(
        checkpoint_store=store,
        allow_unconfigured=True,
    )
    first = open_pipeline.execute(
        InvocationContext(
            principal="agent-1",
            action="noop",
            resource="repo",
            workflow_id="wf-none",
            step_key="step-none",
        ),
        _none_handler,
    )
    assert first.allowed is True
    assert first.from_checkpoint is False
    assert first.result is None
    assert calls == 1

    resumed = open_pipeline.execute(
        InvocationContext(
            principal="agent-1",
            action="noop",
            resource="repo",
            workflow_id="wf-none",
            step_key="step-none",
        ),
        _none_handler,
    )
    assert resumed.allowed is True
    assert resumed.from_checkpoint is True
    assert resumed.result is None
    assert calls == 1


def test_cedar_context_strict_type_matching() -> None:
    rules = [
        PolicyRule(
            rule_id="require-bool-true",
            effect=PolicyEffect.PERMIT,
            actions=["deploy"],
            required_context={"approved": True, "retries": 1},
        )
    ]

    # 1 == True in Python, but strict type check must reject int for bool and bool for int
    mismatched_int_for_bool = evaluate_tool_authorization(
        AuthorizationRequest(
            principal="agent-1",
            action="deploy",
            resource="prod",
            context={"approved": 1, "retries": 1},
        ),
        rules,
    )
    assert mismatched_int_for_bool.allowed is False

    mismatched_bool_for_int = evaluate_tool_authorization(
        AuthorizationRequest(
            principal="agent-1",
            action="deploy",
            resource="prod",
            context={"approved": True, "retries": True},
        ),
        rules,
    )
    assert mismatched_bool_for_int.allowed is False

    matched = evaluate_tool_authorization(
        AuthorizationRequest(
            principal="agent-1",
            action="deploy",
            resource="prod",
            context={"approved": True, "retries": 1},
        ),
        rules,
    )
    assert matched.allowed is True


def test_mcp_hardening_and_policy_hook(tmp_path: Path, monkeypatch) -> None:
    import subprocess
    from unigov.mcp import (
        dispatch_mcp_request,
        handle_unigov_check_drift,
        handle_unigov_get_ready_tasks,
    )

    # 1. check_drift fails closed on non-git dir (non-zero returncode)
    drift_res = handle_unigov_check_drift({"project_path": str(tmp_path)})
    assert drift_res["is_clean"] is False
    assert drift_res["status"] == "ERROR"

    # check_drift fails closed on TimeoutExpired
    def _raise_timeout(*args, **kwargs):
        raise subprocess.TimeoutExpired(cmd="git", timeout=15)

    monkeypatch.setattr(subprocess, "run", _raise_timeout)
    timeout_res = handle_unigov_check_drift({"project_path": str(tmp_path)})
    assert timeout_res["is_clean"] is False
    assert timeout_res["status"] == "ERROR"

    # 2. get_ready_tasks rejects invalid limit
    for bad_limit in (0, -1, True, "5"):
        bad_res = handle_unigov_get_ready_tasks({"project_path": str(tmp_path), "limit": bad_limit})
        assert bad_res["status"] == "ERROR"

    # 3. dispatch_mcp_request validates req, params, arguments are dicts (-32602)
    bad_req = dispatch_mcp_request(["not", "a", "dict"])
    assert bad_req is not None and bad_req["error"]["code"] == -32602

    bad_params = dispatch_mcp_request({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": []})
    assert bad_params is not None and bad_params["error"]["code"] == -32602

    bad_args = dispatch_mcp_request(
        {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "uniskill_status", "arguments": "bad"}}
    )
    assert bad_args is not None and bad_args["error"]["code"] == -32602

    # 4. Optional Cedar policy hook on dispatch_mcp_request
    deny_empty = dispatch_mcp_request(
        {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "unigov_status", "arguments": {"project_path": str(tmp_path)}}},
        policy_rules=[],
    )
    assert deny_empty is not None and deny_empty["error"]["code"] == -32003
    assert "NO_POLICY_CONFIGURED" in deny_empty["error"]["message"]

    rules = [PolicyRule(rule_id="allow-status", effect=PolicyEffect.PERMIT, actions=["unigov_status"])]
    denied_other = dispatch_mcp_request(
        {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "unigov_get_invariants", "arguments": {"project_path": str(tmp_path)}}},
        policy_rules=rules,
    )
    assert denied_other is not None and denied_other["error"]["code"] == -32003

    allowed_status = dispatch_mcp_request(
        {"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": {"name": "unigov_status", "arguments": {"project_path": str(tmp_path)}}},
        policy_rules=rules,
    )
    assert allowed_status is not None and "result" in allowed_status
