"""U3 Governed Execution Lifecycle and Unified Invocation MCP handlers."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any, Dict

from .mcp_core_handlers import _get_project_db


def _run_u3(args: Dict[str, Any], fn: Any) -> Dict[str, Any]:
    from .mcp_lifecycle import MCPGovernanceError

    conn, err = _get_project_db(args)
    if err:
        return err
    try:
        return fn(conn)
    except MCPGovernanceError as exc:
        return exc.to_dict()
    finally:
        conn.close()


def handle_unigov_agent_register(args: Dict[str, Any]) -> Dict[str, Any]:
    from .mcp_lifecycle import register_agent

    return _run_u3(
        args,
        lambda c: register_agent(
            c,
            agent_id=args["agent_id"],
            agent_type=args["agent_type"],
            agent_version=args["agent_version"],
            protocol_version=args["protocol_version"],
            supported_capabilities=args["supported_capabilities"],
            registration_secret=args["registration_secret"],
        ),
    )


def handle_unigov_agent_revoke(args: Dict[str, Any]) -> Dict[str, Any]:
    from .mcp_lifecycle import revoke_agent

    return _run_u3(args, lambda c: revoke_agent(c, agent_id=args["agent_id"], reason=args.get("reason", "revoked")))


def handle_unigov_session_open(args: Dict[str, Any]) -> Dict[str, Any]:
    from .mcp_lifecycle import open_session

    return _run_u3(
        args,
        lambda c: open_session(
            c,
            agent_id=args["agent_id"],
            agent_secret=args["agent_secret"],
            protocol_version=args["protocol_version"],
            workspace_root=args["workspace_root"],
            requested_capabilities=args.get("requested_capabilities"),
            ttl_seconds=int(args.get("ttl_seconds", 1800)),
        ),
    )


def handle_unigov_session_close(args: Dict[str, Any]) -> Dict[str, Any]:
    from .mcp_lifecycle import close_session

    return _run_u3(
        args,
        lambda c: close_session(
            c,
            session_id=args["session_id"],
            agent_id=args["agent_id"],
            disconnect=bool(args.get("disconnect", False)),
        ),
    )


def handle_unigov_discover_tasks(args: Dict[str, Any]) -> Dict[str, Any]:
    from .mcp_lifecycle import discover_tasks

    return _run_u3(
        args,
        lambda c: discover_tasks(
            c,
            session_id=args["session_id"],
            agent_id=args["agent_id"],
            workspace_root=args.get("workspace_root"),
        ),
    )


def handle_unigov_claim_governed_task(args: Dict[str, Any]) -> Dict[str, Any]:
    from .mcp_lifecycle import claim_governed_task

    return _run_u3(
        args,
        lambda c: claim_governed_task(
            c,
            session_id=args["session_id"],
            agent_id=args["agent_id"],
            task_id=args["task_id"],
            lease_seconds=int(args.get("lease_seconds", 300)),
            expected_revision=args.get("expected_revision"),
            idempotency_key=args.get("idempotency_key"),
        ),
    )


def handle_unigov_execution_start(args: Dict[str, Any]) -> Dict[str, Any]:
    from .mcp_lifecycle import start_execution

    return _run_u3(
        args,
        lambda c: start_execution(
            c,
            session_id=args["session_id"],
            agent_id=args["agent_id"],
            task_id=args["task_id"],
            task_revision=args["task_revision"],
            capability=args["capability"],
            operation=args.get("operation"),
            operation_scope=args.get("operation_scope"),
            approval_id=args.get("approval_id"),
            idempotency_key=args.get("idempotency_key"),
        ),
    )


def handle_unigov_heartbeat(args: Dict[str, Any]) -> Dict[str, Any]:
    from .mcp_lifecycle import heartbeat

    return _run_u3(
        args,
        lambda c: heartbeat(
            c,
            session_id=args["session_id"],
            agent_id=args["agent_id"],
            task_id=args["task_id"],
            task_revision=args["task_revision"],
            lease_seconds=int(args.get("lease_seconds", 300)),
        ),
    )


def handle_unigov_report_progress(args: Dict[str, Any]) -> Dict[str, Any]:
    from .mcp_lifecycle import report_progress

    return _run_u3(
        args,
        lambda c: report_progress(
            c,
            session_id=args["session_id"],
            agent_id=args["agent_id"],
            task_id=args["task_id"],
            task_revision=args["task_revision"],
            message=args["message"],
            progress_pct=int(args.get("progress_pct", 50)),
            stage=args.get("stage", "EXECUTING"),
        ),
    )


def handle_unigov_submit_evidence(args: Dict[str, Any]) -> Dict[str, Any]:
    from .mcp_lifecycle import submit_evidence_and_verify

    return _run_u3(
        args,
        lambda c: submit_evidence_and_verify(
            c,
            session_id=args["session_id"],
            agent_id=args["agent_id"],
            task_id=args["task_id"],
            task_revision=args["task_revision"],
            changed_files=args["changed_files"],
            test_command=args["test_command"],
            workspace_root=args["workspace_root"],
            idempotency_key=args.get("idempotency_key"),
        ),
    )


def handle_unigov_cancel_task(args: Dict[str, Any]) -> Dict[str, Any]:
    from .mcp_lifecycle import cancel_execution

    return _run_u3(
        args,
        lambda c: cancel_execution(
            c,
            session_id=args["session_id"],
            agent_id=args["agent_id"],
            task_id=args["task_id"],
            task_revision=args["task_revision"],
            reason=args.get("reason", "Cancelled via MCP"),
            idempotency_key=args.get("idempotency_key"),
        ),
    )


def handle_unigov_recover_execution(args: Dict[str, Any]) -> Dict[str, Any]:
    from .mcp_lifecycle import recover_execution

    return _run_u3(
        args,
        lambda c: recover_execution(
            c,
            session_id=args["session_id"],
            agent_id=args["agent_id"],
            task_id=args["task_id"],
            expected_revision=args["expected_revision"],
        ),
    )


def handle_unigov_diagnostics(args: Dict[str, Any]) -> Dict[str, Any]:
    from .mcp_lifecycle import get_validated_session

    def _diag(c: sqlite3.Connection) -> Dict[str, Any]:
        sess = get_validated_session(c, session_id=args["session_id"], agent_id=args["agent_id"])
        return {
            "ok": True,
            "session_id": sess["session_id"],
            "agent_id": sess["agent_id"],
            "session_status": sess["session_status"],
            "workspace_root": sess["workspace_root"],
            "negotiated_capabilities": json.loads(sess["negotiated_capabilities_json"]),
            "expires_at": sess["expires_at"],
        }

    return _run_u3(args, _diag)


def handle_unigov_invoke(args: Dict[str, Any]) -> Dict[str, Any]:
    from .unified_invocation import MCPInvocationAdapter, build_default_dispatcher

    project_path = Path(str(args.get("project_path", "."))).resolve()
    capability_id = str(args.get("capability_id", "")).strip()
    if not capability_id:
        return {"status": "FAILED", "exit_code": 1, "error": {"code": "MISSING_CAPABILITY_ID", "message": "capability_id is required"}}
    dispatcher = build_default_dispatcher(project_path)
    adapter = MCPInvocationAdapter(dispatcher)
    forwarded_args = {k: v for k, v in args.items() if k not in ("project_path", "capability_id")}
    return adapter.invoke_tool(capability_id, forwarded_args)

