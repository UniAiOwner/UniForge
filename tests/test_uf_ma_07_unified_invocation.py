"""Adversarial and cross-adapter verification suite for UF-MA-07 Unified Invocation Contract."""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any, Dict

import pytest
from typer.testing import CliRunner

from unigov.cli import app as unigov_cli_app
from unigov.auth_provider import (
    TrustedKeyRegistry,
    authenticate_human_principal,
    create_key_record,
    generate_ed25519_keypair,
)
from unigov.credential_issuer import TrustedCredentialIssuer
from unigov.db import get_db, init_workspace_folders
from unigov.governance_approvals import (
    create_approval_challenge,
    record_verified_human_decision,
)
from unigov.mcp import TOOLS_MANIFEST, dispatch_mcp_request
from unigov.turn_ledger import AgentTurnLedger
from unigov.unified_invocation import (
    INVOCATION_CONTRACT_VERSION,
    MAX_JSON_INPUT_BYTES,
    CLIInvocationAdapter,
    CapabilityRegistry,
    CapabilitySpec,
    InvocationIdentity,
    InvocationOrigin,
    InvocationRequest,
    InvocationStatus,
    JSONInvocationAdapter,
    MCPInvocationAdapter,
    PrincipalType,
    UnifiedInvocationDispatcher,
)


def _setup_workspace(tmp_path: Path) -> Path:
    proj = tmp_path / "proj"
    proj.mkdir(parents=True, exist_ok=True)
    init_workspace_folders(proj)
    get_db(proj, require_init=False).close()
    return proj


def _make_dispatcher(proj: Path) -> tuple[UnifiedInvocationDispatcher, Dict[str, int]]:
    reg = CapabilityRegistry()
    calls = {"echo": 0, "governed": 0}

    def _echo(req: InvocationRequest, ctx: Dict[str, Any]) -> Dict[str, Any]:
        calls["echo"] += 1
        return {
            "msg": req.parameters.get("msg", "ok"),
            "origin": req.origin.value,
            "ctx_present": bool(ctx.get("context")),
        }

    def _public_ping(req: InvocationRequest, ctx: Dict[str, Any]) -> Dict[str, Any]:
        return {"pong": True}

    def _governed_op(req: InvocationRequest, ctx: Dict[str, Any]) -> Dict[str, Any]:
        calls["governed"] += 1
        return {"applied": True, "target": req.parameters.get("target")}

    def _secret_emitter(req: InvocationRequest, ctx: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "token": "sk-" + "supersecret1234567890abcdef",
            "auth": "Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9",
            "api_key": "my_secret_value_999",
        }

    def _slow_op(req: InvocationRequest, ctx: Dict[str, Any]) -> Dict[str, Any]:
        time.sleep(0.3)
        return {"done": True}

    def _failing_op(req: InvocationRequest, ctx: Dict[str, Any]) -> Dict[str, Any]:
        raise RuntimeError("boom in handler")

    reg.register(CapabilitySpec(capability_id="test.echo", description="Echo", handler=_echo))
    reg.register(
        CapabilitySpec(
            capability_id="test.public_ping",
            description="Public ping",
            handler=_public_ping,
            allow_unauthenticated=True,
        )
    )
    reg.register(
        CapabilitySpec(
            capability_id="test.required_param",
            description="Requires foo",
            handler=_echo,
            required_params=["foo"],
        )
    )
    reg.register(
        CapabilitySpec(
            capability_id="test.governed",
            description="Governed op",
            handler=_governed_op,
            requires_human_approval=True,
            required_params=["target"],
        )
    )
    reg.register(
        CapabilitySpec(
            capability_id="test.secret",
            description="Emits secrets",
            handler=_secret_emitter,
        )
    )
    reg.register(
        CapabilitySpec(
            capability_id="test.slow",
            description="Slow op",
            handler=_slow_op,
            timeout_seconds=0.05,
        )
    )
    reg.register(
        CapabilitySpec(
            capability_id="test.fail",
            description="Failing op",
            handler=_failing_op,
        )
    )
    return UnifiedInvocationDispatcher(project_root=proj, registry=reg), calls


def test_01_contract_version_and_serialization(tmp_path: Path) -> None:
    proj = _setup_workspace(tmp_path)
    disp, _ = _make_dispatcher(proj)
    res = CLIInvocationAdapter(disp).invoke(capability_id="test.echo", parameters={"msg": "hi"})
    assert res.contract_version == INVOCATION_CONTRACT_VERSION
    assert res.status == InvocationStatus.COMPLETED
    assert res.exit_code == 0
    raw = json.loads(res.model_dump_json())
    assert raw["contract_version"] == "1.0"
    assert raw["origin"] == "CLI"


def test_02_malformed_request_extra_forbid() -> None:
    with pytest.raises(Exception):
        InvocationRequest.model_validate(
            {
                "origin": "json",
                "capability_id": "test.echo",
                "unknown_field": 123,
            }
        )


def test_03_json_adapter_malformed_and_oversized(tmp_path: Path) -> None:
    proj = _setup_workspace(tmp_path)
    disp, _ = _make_dispatcher(proj)
    adapter = JSONInvocationAdapter(disp)

    bad = json.loads(adapter.invoke_json("{not valid json"))
    assert bad["status"] == "FAILED"
    assert bad["error"]["code"] == "INVALID_JSON_REQUEST"

    huge = json.dumps({"capability_id": "test.echo", "parameters": {"pad": "x" * (MAX_JSON_INPUT_BYTES + 100)}})
    oversized = json.loads(adapter.invoke_json(huge))
    assert oversized["status"] == "FAILED"
    assert oversized["error"]["code"] == "PAYLOAD_TOO_LARGE"


def test_04_unknown_capability_fails_closed(tmp_path: Path) -> None:
    proj = _setup_workspace(tmp_path)
    disp, _ = _make_dispatcher(proj)
    res = CLIInvocationAdapter(disp).invoke(capability_id="does.not.exist")
    assert res.status == InvocationStatus.FAILED
    assert res.exit_code == 1
    assert res.error is not None
    assert res.error.code == "UNKNOWN_CAPABILITY"


def test_05_missing_required_parameters(tmp_path: Path) -> None:
    proj = _setup_workspace(tmp_path)
    disp, _ = _make_dispatcher(proj)
    res = CLIInvocationAdapter(disp).invoke(capability_id="test.required_param", parameters={})
    assert res.status == InvocationStatus.FAILED
    assert res.error is not None
    assert res.error.code == "INVALID_PARAMETERS"
    assert "foo" in res.error.message


def test_06_cli_adapter_execution(tmp_path: Path) -> None:
    proj = _setup_workspace(tmp_path)
    disp, _ = _make_dispatcher(proj)
    res = CLIInvocationAdapter(disp).invoke(capability_id="test.echo", parameters={"msg": "cli-hello"})
    assert res.origin == InvocationOrigin.CLI
    assert res.status == InvocationStatus.COMPLETED
    assert res.output["msg"] == "cli-hello"


def test_07_json_adapter_execution(tmp_path: Path) -> None:
    proj = _setup_workspace(tmp_path)
    disp, _ = _make_dispatcher(proj)
    payload = json.dumps(
        {
            "capability_id": "test.echo",
            "parameters": {"msg": "json-hello"},
            "identity": {"actor_id": "json-client", "claimed_principal_type": "SERVICE_AUTHENTICATED"},
        }
    )
    res = json.loads(JSONInvocationAdapter(disp).invoke_json(payload))
    assert res["origin"] == "JSON"
    assert res["status"] == "COMPLETED"
    assert res["output"]["msg"] == "json-hello"


def test_08_mcp_adapter_execution(tmp_path: Path) -> None:
    proj = _setup_workspace(tmp_path)
    disp, _ = _make_dispatcher(proj)
    res = MCPInvocationAdapter(disp).invoke_tool("test.echo", {"parameters": {"msg": "mcp-hello"}})
    assert res["origin"] == "MCP"
    assert res["status"] == "COMPLETED"
    assert res["output"]["msg"] == "mcp-hello"


def test_09_cross_adapter_behavioral_equivalence(tmp_path: Path) -> None:
    proj = _setup_workspace(tmp_path)
    disp, _ = _make_dispatcher(proj)
    cli_res = CLIInvocationAdapter(disp).invoke(capability_id="test.echo", parameters={"msg": "same"})
    json_res = json.loads(
        JSONInvocationAdapter(disp).invoke_json(
            json.dumps(
                {
                    "capability_id": "test.echo",
                    "parameters": {"msg": "same"},
                    "identity": {"actor_id": "json-client", "claimed_principal_type": "SERVICE_AUTHENTICATED"},
                }
            )
        )
    )
    mcp_res = MCPInvocationAdapter(disp).invoke_tool("test.echo", {"parameters": {"msg": "same"}})

    assert cli_res.status.value == json_res["status"] == mcp_res["status"] == "COMPLETED"
    assert cli_res.exit_code == json_res["exit_code"] == mcp_res["exit_code"] == 0
    assert cli_res.output["msg"] == json_res["output"]["msg"] == mcp_res["output"]["msg"] == "same"
    assert cli_res.governance_outcome["approved"] is True
    assert json_res["governance_outcome"]["approved"] is True
    assert mcp_res["governance_outcome"]["approved"] is True


def test_10_unauthenticated_rejected_on_protected_capability(tmp_path: Path) -> None:
    proj = _setup_workspace(tmp_path)
    disp, _ = _make_dispatcher(proj)
    res = CLIInvocationAdapter(disp).invoke(
        capability_id="test.echo",
        actor_id="anon",
        principal_type=PrincipalType.UNAUTHENTICATED,
    )
    assert res.status == InvocationStatus.DENIED
    assert res.error is not None
    assert res.error.code == "UNAUTHENTICATED_CALLER"


def test_11_unauthenticated_allowed_on_public_capability(tmp_path: Path) -> None:
    proj = _setup_workspace(tmp_path)
    disp, _ = _make_dispatcher(proj)
    res = CLIInvocationAdapter(disp).invoke(
        capability_id="test.public_ping",
        actor_id="anon",
        principal_type=PrincipalType.UNAUTHENTICATED,
    )
    assert res.status == InvocationStatus.COMPLETED
    assert res.output["pong"] is True


def test_12_governed_capability_preserves_authorization_pending(tmp_path: Path) -> None:
    proj = _setup_workspace(tmp_path)
    disp, calls = _make_dispatcher(proj)
    res = CLIInvocationAdapter(disp).invoke(
        capability_id="test.governed",
        parameters={"target": "prod"},
    )
    assert res.status == InvocationStatus.AUTHORIZATION_PENDING
    assert res.exit_code == 2
    assert calls["governed"] == 0


def test_13_claimed_human_authenticated_cannot_bypass_unigov_db(tmp_path: Path) -> None:
    proj = _setup_workspace(tmp_path)
    disp, calls = _make_dispatcher(proj)
    res = json.loads(
        JSONInvocationAdapter(disp).invoke_json(
            json.dumps(
                {
                    "capability_id": "test.governed",
                    "parameters": {"target": "prod"},
                    "identity": {
                        "actor_id": "spoofed_founder",
                        "claimed_principal_type": "HUMAN_AUTHENTICATED",
                    },
                }
            )
        )
    )
    assert res["status"] == "AUTHORIZATION_PENDING"
    assert res["exit_code"] == 2
    assert calls["governed"] == 0


def test_14_mcp_rejects_forbidden_override_fields(tmp_path: Path) -> None:
    proj = _setup_workspace(tmp_path)
    disp, calls = _make_dispatcher(proj)
    adapter = MCPInvocationAdapter(disp)
    for field in ("human_approved", "approved", "bypass_gov", "force"):
        res = adapter.invoke_tool("test.governed", {"parameters": {"target": "prod"}, field: True})
        assert res["status"] == "DENIED"
        assert res["error"]["code"] == "FORBIDDEN_MCP_OVERRIDE_FIELD"
    assert calls["governed"] == 0


def test_15_mcp_rejects_non_dict_and_invalid_principal_cleanly(tmp_path: Path) -> None:
    proj = _setup_workspace(tmp_path)
    disp, _ = _make_dispatcher(proj)
    adapter = MCPInvocationAdapter(disp)

    bad_type = adapter.invoke_tool("test.echo", ["not", "a", "dict"])  # type: ignore[arg-type]
    assert bad_type["status"] == "FAILED"
    assert bad_type["error"]["code"] == "INVALID_MCP_ARGUMENTS"

    bad_principal = adapter.invoke_tool("test.echo", {"principal_type": "superadmin"})
    assert bad_principal["status"] == "FAILED"
    assert bad_principal["error"]["code"] == "INVALID_MCP_ARGUMENTS"


def test_16_governed_capability_executes_after_real_ed25519_human_approval(tmp_path: Path) -> None:
    proj = _setup_workspace(tmp_path)
    disp, calls = _make_dispatcher(proj)

    # First call creates PENDING_APPROVAL
    pending_res = CLIInvocationAdapter(disp).invoke(
        capability_id="test.governed",
        parameters={"target": "prod"},
    )
    assert pending_res.status == InvocationStatus.AUTHORIZATION_PENDING
    approval_id = str(pending_res.governance_outcome["approval_request_id"])
    assert approval_id.startswith("apr-")

    # Ephemeral Ed25519 keypair + trusted registry + signed credential
    auth_dir = tmp_path / "auth"
    reg_path = auth_dir / "trusted_principals.json"
    pw = "founder-ephemeral-pass-2026"
    p_priv, p_pub = generate_ed25519_keypair(key_dir=auth_dir / "keys", key_id="p-key-1", passphrase=pw)
    i_priv, i_pub = generate_ed25519_keypair(key_dir=auth_dir / "keys", key_id="i-key-1", passphrase=pw)
    TrustedKeyRegistry(reg_path).save_records(
        [
            create_key_record(
                key_id="p-key-1",
                principal_id="shoeb_ahmad",
                principal_role="founder",
                issuer_id="unigov-local-founder-issuer",
                key_type="principal",
                public_key_bytes=p_pub,
            ),
            create_key_record(
                key_id="i-key-1",
                principal_id="unigov-local-founder-issuer",
                principal_role="founder",
                issuer_id="unigov-local-founder-issuer",
                key_type="issuer",
                public_key_bytes=i_pub,
            ),
        ]
    )
    issuer = TrustedCredentialIssuer(
        issuer_id="unigov-local-founder-issuer",
        issuer_key_id="i-key-1",
        issuer_private_key_path=i_priv,
        registry_path=reg_path,
    )
    db_path = proj / ".unigov" / "state.db"
    ch = create_approval_challenge(
        db_path,
        approval_request_id=approval_id,
        operation_bindings={"capability_id": "test.governed", "target": "prod"},
    )
    assertion = authenticate_human_principal(
        challenge=ch,
        principal_id="shoeb_ahmad",
        principal_role="founder",
        key_id="p-key-1",
        private_key_path=p_priv,
        passphrase_reader=lambda _p: pw,
        enforce_tty=False,
    )
    cred = issuer.issue_credential(
        challenge=ch,
        assertion=assertion,
        issuer_passphrase=pw,
        enforce_tty=False,
        ttl_seconds=300,
    )
    record_verified_human_decision(
        db_path,
        registry_path=reg_path,
        credential=cred,
        expected_scope={"capability_id": "test.governed", "parameters": {"target": "prod"}},
        expected_bindings={"capability_id": "test.governed", "target": "prod"},
    )

    # Second call with same capability, scope, and approval_request_id now succeeds via DB verification
    ok_res = CLIInvocationAdapter(disp).invoke(
        capability_id="test.governed",
        parameters={"target": "prod"},
        approval_request_id=approval_id,
    )
    assert ok_res.status == InvocationStatus.COMPLETED
    assert ok_res.exit_code == 0
    assert ok_res.output["applied"] is True
    assert calls["governed"] == 1


def test_17_tampered_scope_does_not_reuse_other_approval(tmp_path: Path) -> None:
    proj = _setup_workspace(tmp_path)
    disp, calls = _make_dispatcher(proj)
    res1 = CLIInvocationAdapter(disp).invoke(capability_id="test.governed", parameters={"target": "staging"})
    assert res1.status == InvocationStatus.AUTHORIZATION_PENDING
    res2 = CLIInvocationAdapter(disp).invoke(capability_id="test.governed", parameters={"target": "prod"})
    assert res2.status == InvocationStatus.AUTHORIZATION_PENDING
    assert res1.governance_outcome["approval_request_id"] != res2.governance_outcome["approval_request_id"]
    assert calls["governed"] == 0


def test_18_path_traversal_outside_workspace_denied(tmp_path: Path) -> None:
    proj = _setup_workspace(tmp_path)
    disp, calls = _make_dispatcher(proj)
    res = CLIInvocationAdapter(disp).invoke(
        capability_id="test.echo",
        parameters={"target_path": "../../etc/passwd"},
    )
    assert res.status == InvocationStatus.DENIED
    assert res.error is not None
    assert res.error.code == "SECURITY_REJECTED"
    assert calls["echo"] == 0


def test_19_nested_path_traversal_denied(tmp_path: Path) -> None:
    proj = _setup_workspace(tmp_path)
    disp, calls = _make_dispatcher(proj)
    res = MCPInvocationAdapter(disp).invoke_tool(
        "test.echo",
        {"parameters": {"nested": {"workspace_path": "/etc/shadow"}}},
    )
    assert res["status"] == "DENIED"
    assert res["error"]["code"] == "SECURITY_REJECTED"
    assert calls["echo"] == 0


def test_20_secret_redaction_in_output_and_ledger(tmp_path: Path) -> None:
    proj = _setup_workspace(tmp_path)
    disp, _ = _make_dispatcher(proj)
    res = CLIInvocationAdapter(disp).invoke(capability_id="test.secret")
    assert res.status == InvocationStatus.COMPLETED
    dumped = res.model_dump_json()
    assert ("sk-" + "supersecret1234567890abcdef") not in dumped
    assert "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9" not in dumped
    assert "my_secret_value_999" not in dumped
    assert "[REDACTED]" in dumped

    ledger = AgentTurnLedger(proj / ".unigov" / "turn_ledger.db")
    events = ledger.list_events(res.turn_id)
    joined = json.dumps(events, default=str)
    assert ("sk-" + "supersecret1234567890abcdef") not in joined


def test_21_idempotency_replay_returns_cached_result(tmp_path: Path) -> None:
    proj = _setup_workspace(tmp_path)
    disp, calls = _make_dispatcher(proj)
    r1 = CLIInvocationAdapter(disp).invoke(
        capability_id="test.echo",
        parameters={"msg": "once"},
        idempotency_key="idem-1",
    )
    r2 = CLIInvocationAdapter(disp).invoke(
        capability_id="test.echo",
        parameters={"msg": "once"},
        idempotency_key="idem-1",
    )
    assert r1.status == InvocationStatus.COMPLETED
    assert r2.status == InvocationStatus.COMPLETED
    assert r2.idempotent_replay is True
    assert calls["echo"] == 1


def test_22_idempotency_conflict_rejected(tmp_path: Path) -> None:
    proj = _setup_workspace(tmp_path)
    disp, calls = _make_dispatcher(proj)
    CLIInvocationAdapter(disp).invoke(
        capability_id="test.echo",
        parameters={"msg": "one"},
        idempotency_key="idem-2",
    )
    conflict = CLIInvocationAdapter(disp).invoke(
        capability_id="test.echo",
        parameters={"msg": "two"},
        idempotency_key="idem-2",
    )
    assert conflict.status == InvocationStatus.DENIED
    assert conflict.error is not None
    assert conflict.error.code == "IDEMPOTENCY_CONFLICT"
    assert calls["echo"] == 1


def test_23_pre_execution_cancellation(tmp_path: Path) -> None:
    proj = _setup_workspace(tmp_path)
    disp, calls = _make_dispatcher(proj)
    req = InvocationRequest(
        origin=InvocationOrigin.JSON,
        capability_id="test.echo",
        cancelled=True,
        identity=InvocationIdentity(actor_id="c", claimed_principal_type=PrincipalType.AGENT),
    )
    res = disp.dispatch(req)
    assert res.status == InvocationStatus.CANCELLED
    assert res.error is not None
    assert res.error.code == "INVOCATION_CANCELLED"
    assert calls["echo"] == 0


def test_24_execution_timeout(tmp_path: Path) -> None:
    proj = _setup_workspace(tmp_path)
    disp, _ = _make_dispatcher(proj)
    res = CLIInvocationAdapter(disp).invoke(capability_id="test.slow", timeout_seconds=0.05)
    assert res.status == InvocationStatus.TIMED_OUT
    assert res.exit_code == 124
    assert res.error is not None
    assert res.error.code == "EXECUTION_TIMEOUT"
    assert res.error.retryable is True


def test_25_handler_exception_returns_structured_error(tmp_path: Path) -> None:
    proj = _setup_workspace(tmp_path)
    disp, _ = _make_dispatcher(proj)
    res = CLIInvocationAdapter(disp).invoke(capability_id="test.fail")
    assert res.status == InvocationStatus.FAILED
    assert res.exit_code == 1
    assert res.error is not None
    assert res.error.code == "EXECUTION_ERROR"
    assert "boom in handler" in res.error.message


def test_26_ma06_ledger_records_and_verifies_hash_chain(tmp_path: Path) -> None:
    proj = _setup_workspace(tmp_path)
    disp, _ = _make_dispatcher(proj)
    res = CLIInvocationAdapter(disp).invoke(capability_id="test.echo", parameters={"msg": "ledger"})
    assert res.turn_id is not None
    ledger = AgentTurnLedger(proj / ".unigov" / "turn_ledger.db")
    ok, _ = ledger.verify_turn_integrity(res.turn_id)
    assert ok is True
    events = ledger.list_events(res.turn_id)
    assert len(events) >= 2


def test_27_ma05_progressive_context_attached(tmp_path: Path) -> None:
    proj = _setup_workspace(tmp_path)
    disp, _ = _make_dispatcher(proj)
    res = CLIInvocationAdapter(disp).invoke(
        capability_id="test.echo",
        parameters={"msg": "ctx"},
        context_query="Check unified invocation context",
    )
    assert res.status == InvocationStatus.COMPLETED
    assert res.output["ctx_present"] is True
    assert "candidates_evaluated" in res.context_diagnostics


def test_28_unigov_cli_invoke_command_e2e(tmp_path: Path) -> None:
    proj = _setup_workspace(tmp_path)
    runner = CliRunner()
    out = runner.invoke(
        unigov_cli_app,
        ["invoke", "unigov.status", "--project", str(proj), "--json"],
    )
    assert out.exit_code == 0, out.output
    data = json.loads(out.output)
    assert data["status"] == "COMPLETED"
    assert data["origin"] == "CLI"
    assert data["output"]["db_exists"] is True


def test_29_mcp_manifest_and_dispatch_unigov_invoke(tmp_path: Path) -> None:
    proj = _setup_workspace(tmp_path)
    assert any(t["name"] == "unigov_invoke" for t in TOOLS_MANIFEST)
    resp = dispatch_mcp_request(
        {
            "jsonrpc": "2.0",
            "id": 99,
            "method": "tools/call",
            "params": {
                "name": "unigov_invoke",
                "arguments": {
                    "project_path": str(proj),
                    "capability_id": "unigov.status",
                    "parameters": {},
                },
            },
        }
    )
    assert resp is not None
    payload = json.loads(resp["result"]["content"][0]["text"])
    assert payload["status"] == "COMPLETED"
    assert payload["origin"] == "MCP"
    assert payload["output"]["db_exists"] is True


def test_30_mcp_dispatch_blocks_governed_override_and_preserves_pending(tmp_path: Path) -> None:
    proj = _setup_workspace(tmp_path)
    blocked = dispatch_mcp_request(
        {
            "jsonrpc": "2.0",
            "id": 100,
            "method": "tools/call",
            "params": {
                "name": "unigov_invoke",
                "arguments": {
                    "project_path": str(proj),
                    "capability_id": "unigov.governed.action",
                    "parameters": {"action": "wipe"},
                    "human_approved": True,
                },
            },
        }
    )
    assert blocked is not None
    blocked_payload = json.loads(blocked["result"]["content"][0]["text"])
    assert blocked_payload["status"] == "DENIED"
    assert blocked_payload["error"]["code"] == "FORBIDDEN_MCP_OVERRIDE_FIELD"

    pending = dispatch_mcp_request(
        {
            "jsonrpc": "2.0",
            "id": 101,
            "method": "tools/call",
            "params": {
                "name": "unigov_invoke",
                "arguments": {
                    "project_path": str(proj),
                    "capability_id": "unigov.governed.action",
                    "parameters": {"action": "wipe"},
                },
            },
        }
    )
    assert pending is not None
    pending_payload = json.loads(pending["result"]["content"][0]["text"])
    assert pending_payload["status"] == "AUTHORIZATION_PENDING"
    assert pending_payload["exit_code"] == 2
