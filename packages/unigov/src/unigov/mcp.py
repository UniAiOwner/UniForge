"""Native Model Context Protocol (MCP) stdio Server for UniGov.

Enables AI IDEs and agents (Antigravity, Claude Code, Cursor) to natively query
the UniGov Deterministic State Machine via standard JSON-RPC 2.0 tool calls.
Universally dynamic across any target project directory with zero static path locks.
"""

import json
import sys
from typing import Any, Dict, List, Optional

from .cedar_policy import PolicyRule
from .invocation_middleware import (
    InvocationContext,
    InvocationMiddlewarePipeline,
    StepCheckpointStore,
)
from .mcp_core_handlers import (
    _get_project_db,
    handle_unigov_check_drift,
    handle_unigov_claim_task,
    handle_unigov_get_invariants,
    handle_unigov_get_ready_tasks,
    handle_unigov_recover_state,
    handle_unigov_rollback_task,
    handle_unigov_screen_diff,
    handle_unigov_screen_render,
    handle_unigov_screen_verify,
    handle_unigov_status,
    handle_unigov_transition_task,
    handle_uniskill_compose,
    handle_uniskill_ensure,
    handle_uniskill_eval,
    handle_uniskill_extract,
    handle_uniskill_route,
    handle_uniskill_run_script,
    handle_uniskill_status,
)
from .mcp_lifecycle_handlers import (
    _run_u3,
    handle_unigov_agent_register,
    handle_unigov_agent_revoke,
    handle_unigov_cancel_task,
    handle_unigov_claim_governed_task,
    handle_unigov_diagnostics,
    handle_unigov_discover_tasks,
    handle_unigov_execution_start,
    handle_unigov_heartbeat,
    handle_unigov_invoke,
    handle_unigov_recover_execution,
    handle_unigov_report_progress,
    handle_unigov_session_close,
    handle_unigov_session_open,
    handle_unigov_submit_evidence,
)
from .mcp_manifest import TOOLS_MANIFEST

__all__ = [
    "TOOLS_MANIFEST",
    "TOOL_HANDLERS",
    "_get_project_db",
    "_run_u3",
    "dispatch_mcp_request",
    "handle_unigov_agent_register",
    "handle_unigov_agent_revoke",
    "handle_unigov_cancel_task",
    "handle_unigov_check_drift",
    "handle_unigov_claim_governed_task",
    "handle_unigov_claim_task",
    "handle_unigov_diagnostics",
    "handle_unigov_discover_tasks",
    "handle_unigov_execution_start",
    "handle_unigov_get_invariants",
    "handle_unigov_get_ready_tasks",
    "handle_unigov_heartbeat",
    "handle_unigov_invoke",
    "handle_unigov_recover_execution",
    "handle_unigov_recover_state",
    "handle_unigov_report_progress",
    "handle_unigov_rollback_task",
    "handle_unigov_screen_diff",
    "handle_unigov_screen_render",
    "handle_unigov_screen_verify",
    "handle_unigov_session_close",
    "handle_unigov_session_open",
    "handle_unigov_status",
    "handle_unigov_submit_evidence",
    "handle_unigov_transition_task",
    "handle_uniskill_compose",
    "handle_uniskill_ensure",
    "handle_uniskill_eval",
    "handle_uniskill_extract",
    "handle_uniskill_route",
    "handle_uniskill_run_script",
    "handle_uniskill_status",
    "run_mcp_server",
    "set_mcp_policy_rules",
]


TOOL_HANDLERS = {
    "unigov_status": handle_unigov_status,
    "unigov_get_ready_tasks": handle_unigov_get_ready_tasks,
    "unigov_get_invariants": handle_unigov_get_invariants,
    "unigov_check_drift": handle_unigov_check_drift,
    "unigov_claim_task": handle_unigov_claim_task,
    "unigov_transition_task": handle_unigov_transition_task,
    "unigov_rollback_task": handle_unigov_rollback_task,
    "unigov_recover_state": handle_unigov_recover_state,
    "uniskill_route": handle_uniskill_route,
    "uniskill_ensure": handle_uniskill_ensure,
    "uniskill_eval": handle_uniskill_eval,
    "uniskill_run_script": handle_uniskill_run_script,
    "uniskill_status": handle_uniskill_status,
    "uniskill_extract": handle_uniskill_extract,
    "uniskill_compose": handle_uniskill_compose,
    "unigov_screen_render": handle_unigov_screen_render,
    "unigov_screen_diff": handle_unigov_screen_diff,
    "unigov_screen_verify": handle_unigov_screen_verify,
    "unigov_agent_register": handle_unigov_agent_register,
    "unigov_agent_revoke": handle_unigov_agent_revoke,
    "unigov_session_open": handle_unigov_session_open,
    "unigov_session_close": handle_unigov_session_close,
    "unigov_discover_tasks": handle_unigov_discover_tasks,
    "unigov_claim_governed_task": handle_unigov_claim_governed_task,
    "unigov_execution_start": handle_unigov_execution_start,
    "unigov_heartbeat": handle_unigov_heartbeat,
    "unigov_report_progress": handle_unigov_report_progress,
    "unigov_submit_evidence": handle_unigov_submit_evidence,
    "unigov_cancel_task": handle_unigov_cancel_task,
    "unigov_recover_execution": handle_unigov_recover_execution,
    "unigov_diagnostics": handle_unigov_diagnostics,
    "unigov_invoke": handle_unigov_invoke,
}


_SERVER_POLICY_RULES: Optional[List[PolicyRule]] = None


def set_mcp_policy_rules(rules: Optional[List[PolicyRule]]) -> None:
    """Configure server-level Cedar policy rules for MCP tool dispatch (None disables gate for legacy compatibility)."""
    global _SERVER_POLICY_RULES
    _SERVER_POLICY_RULES = rules


def dispatch_mcp_request(*args: Any, **kwargs: Any) -> Optional[Dict[str, Any]]:
    """Handles an individual JSON-RPC 2.0 MCP request.
    Supports both legacy dispatch_mcp_request(conn, req) and modern dispatch_mcp_request(req).
    """
    if len(args) == 2:
        req = args[1]
    elif len(args) == 1:
        req = args[0]
    else:
        req = kwargs.get("req", {})

    if not isinstance(req, dict):
        return {
            "jsonrpc": "2.0",
            "id": None,
            "error": {"code": -32602, "message": "Invalid Params: request must be a JSON object."},
        }

    method = req.get("method")
    req_id = req.get("id")

    if "params" in req and not isinstance(req["params"], dict):
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {"code": -32602, "message": "Invalid Params: 'params' must be an object."},
        }

    policy_rules: Optional[List[PolicyRule]] = kwargs.get("policy_rules", _SERVER_POLICY_RULES)
    checkpoint_store: Optional[StepCheckpointStore] = kwargs.get("checkpoint_store")

    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": "2024-11-05",
                "capabilities": {
                    "tools": {},
                    "resources": {},
                },
                "serverInfo": {
                    "name": "unigov-mcp-server",
                    "version": "0.8.0",
                },
            },
        }

    elif method == "resources/list":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "resources": [
                    {
                        "uri": "unigov://capabilities",
                        "name": "UniGov Permitted Agent Capabilities",
                        "mimeType": "application/json",
                    },
                    {
                        "uri": "unigov://protocol",
                        "name": "UniGov Antigravity MCP Lifecycle Contract",
                        "mimeType": "application/json",
                    },
                ]
            },
        }

    elif method == "resources/read":
        from .mcp_lifecycle import (
            HUMAN_APPROVAL_REQUIRED_OPERATIONS,
            PERMITTED_AGENT_CAPABILITIES,
            SUPPORTED_MCP_PROTOCOL_VERSION,
        )

        uri = req.get("params", {}).get("uri", "")
        if uri == "unigov://capabilities":
            body = {
                "permitted_capabilities": sorted(PERMITTED_AGENT_CAPABILITIES),
                "human_approval_required_operations": sorted(HUMAN_APPROVAL_REQUIRED_OPERATIONS),
            }
        elif uri == "unigov://protocol":
            body = {
                "protocol_version": SUPPORTED_MCP_PROTOCOL_VERSION,
                "lifecycle_stages": [
                    "DISCOVERED",
                    "CLAIMED",
                    "AUTHORIZED",
                    "EXECUTING",
                    "EVIDENCE_SUBMITTED",
                    "VERIFYING",
                    "COMPLETED",
                ],
            }
        else:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32602, "message": f"Unknown resource URI: {uri}"},
            }
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "contents": [
                    {"uri": uri, "mimeType": "application/json", "text": json.dumps(body, indent=2)}
                ]
            },
        }

    elif method == "tools/list":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "tools": TOOLS_MANIFEST,
            },
        }

    elif method == "tools/call":
        params = req.get("params")
        if params is None:
            params = {}
        if not isinstance(params, dict):
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32602, "message": "Invalid Params: 'params' must be an object."},
            }
        name = params.get("name")
        if "arguments" in params and not isinstance(params["arguments"], dict):
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32602, "message": "Invalid Params: 'arguments' must be an object."},
            }
        tool_args: Dict[str, Any] = params.get("arguments") or {}

        handler = TOOL_HANDLERS.get(name)
        if not handler:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {
                    "code": -32601,
                    "message": f"Method / tool '{name}' not found.",
                },
            }

        try:
            if policy_rules is not None:
                pipeline = InvocationMiddlewarePipeline(
                    policy_rules=policy_rules,
                    checkpoint_store=checkpoint_store,
                    allow_unconfigured=False,
                )
                auth_ctx = params.get("auth_context")
                ctx = InvocationContext(
                    principal=str(
                        tool_args.get("agent_id")
                        or tool_args.get("actor")
                        or tool_args.get("actor_id")
                        or params.get("principal")
                        or "mcp-client"
                    ),
                    action=str(name),
                    resource=str(
                        tool_args.get("project_path")
                        or tool_args.get("task_id")
                        or tool_args.get("screen_file")
                        or "."
                    ),
                    payload=tool_args,
                    auth_context=auth_ctx if isinstance(auth_ctx, dict) else {},
                    workflow_id=params.get("workflow_id") if isinstance(params.get("workflow_id"), str) else None,
                    step_key=params.get("step_key") if isinstance(params.get("step_key"), str) else None,
                )
                outcome = pipeline.execute(ctx, lambda c: handler(c.payload))
                if not outcome.allowed:
                    return {
                        "jsonrpc": "2.0",
                        "id": req_id,
                        "error": {
                            "code": -32003,
                            "message": outcome.error or "POLICY_DENIED",
                        },
                    }
                result_data = outcome.result
            else:
                result_data = handler(tool_args)
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [
                        {
                            "type": "text",
                            "text": json.dumps(result_data, indent=2),
                        }
                    ],
                },
            }
        except Exception as exc:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "isError": True,
                "result": {
                    "content": [{"type": "text", "text": f"Execution error: {exc}"}],
                },
            }

    elif req_id is not None:
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {
                "code": -32601,
                "message": f"Unsupported method: {method}",
            },
        }

    return None


def run_mcp_server(policy_rules: Optional[List[PolicyRule]] = None) -> None:
    """Runs the MCP server over stdio, processing newline-delimited JSON-RPC messages."""
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
            resp = dispatch_mcp_request(req, policy_rules=policy_rules)
            if resp:
                sys.stdout.write(json.dumps(resp) + "\n")
                sys.stdout.flush()
        except Exception as exc:
            err_resp = {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32700, "message": f"Parse error: {exc}"},
            }
            sys.stdout.write(json.dumps(err_resp) + "\n")
            sys.stdout.flush()
