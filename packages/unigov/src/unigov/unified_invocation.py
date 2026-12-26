"""UF-MA-07: Unified Governed Invocation Contract (CLI, JSON, MCP).

Converges CLI, structured JSON, and MCP tool invocations onto a single governed
execution lifecycle:
    Receive -> Parse -> Validate -> Authenticate -> Resolve Capability
    -> Evaluate Policy -> Authorize -> Execute -> Verify -> Record -> Return
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from .unified_invocation_dispatcher import UnifiedInvocationDispatcher
from .unified_invocation_models import (
    INVOCATION_CONTRACT_VERSION,
    MAX_JSON_INPUT_BYTES,
    CapabilityRegistry,
    CapabilitySpec,
    InvocationError,
    InvocationIdentity,
    InvocationOrigin,
    InvocationRequest,
    InvocationResult,
    InvocationStatus,
    PrincipalType,
    _check_path_params,
    _digest_dict,
)

__all__ = [
    "INVOCATION_CONTRACT_VERSION",
    "MAX_JSON_INPUT_BYTES",
    "CLIInvocationAdapter",
    "CapabilityRegistry",
    "CapabilitySpec",
    "InvocationError",
    "InvocationIdentity",
    "InvocationOrigin",
    "InvocationRequest",
    "InvocationResult",
    "InvocationStatus",
    "JSONInvocationAdapter",
    "MCPInvocationAdapter",
    "PrincipalType",
    "UnifiedInvocationDispatcher",
    "_build_sandbox_inspect_source",
    "_check_path_params",
    "_digest_dict",
    "build_default_dispatcher",
]


class CLIInvocationAdapter:
    """Normalizes CLI arguments into InvocationRequest and dispatches through shared lifecycle."""

    def __init__(self, dispatcher: UnifiedInvocationDispatcher) -> None:
        self.dispatcher = dispatcher

    def invoke(
        self,
        *,
        capability_id: str,
        parameters: dict[str, Any] | None = None,
        actor_id: str = "cli-operator",
        principal_type: PrincipalType = PrincipalType.SERVICE_AUTHENTICATED,
        task_id: str | None = None,
        context_query: str | None = None,
        idempotency_key: str | None = None,
        approval_request_id: str | None = None,
        evidence_ids: list[str] | None = None,
        timeout_seconds: float = 30.0,
    ) -> InvocationResult:
        req = InvocationRequest(
            origin=InvocationOrigin.CLI,
            capability_id=capability_id,
            parameters=parameters or {},
            task_id=task_id,
            context_query=context_query,
            idempotency_key=idempotency_key,
            approval_request_id=approval_request_id,
            evidence_ids=list(evidence_ids or []),
            timeout_seconds=timeout_seconds,
            identity=InvocationIdentity(actor_id=actor_id, claimed_principal_type=principal_type),
        )
        return self.dispatcher.dispatch(req)


class JSONInvocationAdapter:
    """Validates bounded JSON envelopes strictly (extra='forbid') and dispatches."""

    def __init__(self, dispatcher: UnifiedInvocationDispatcher) -> None:
        self.dispatcher = dispatcher

    def invoke_json(self, raw_json: str) -> str:
        if len(raw_json.encode("utf-8")) > MAX_JSON_INPUT_BYTES:
            err = InvocationResult(
                invocation_id="inv-oversized",
                origin=InvocationOrigin.JSON,
                capability_id="unknown",
                status=InvocationStatus.FAILED,
                exit_code=1,
                error=InvocationError(
                    code="PAYLOAD_TOO_LARGE",
                    message=f"JSON payload exceeds {MAX_JSON_INPUT_BYTES} bytes.",
                ),
            )
            return err.model_dump_json()
        try:
            data = json.loads(raw_json)
            if isinstance(data, dict):
                data.setdefault("origin", InvocationOrigin.JSON.value)
            req = InvocationRequest.model_validate(data)
            req = req.model_copy(update={"origin": InvocationOrigin.JSON})
        except (json.JSONDecodeError, ValidationError, TypeError, ValueError) as exc:
            err = InvocationResult(
                invocation_id="inv-invalid-json",
                origin=InvocationOrigin.JSON,
                capability_id="unknown",
                status=InvocationStatus.FAILED,
                exit_code=1,
                error=InvocationError(code="INVALID_JSON_REQUEST", message=str(exc)),
            )
            return err.model_dump_json()
        return self.dispatcher.dispatch(req).model_dump_json()


class MCPInvocationAdapter:
    """Normalizes MCP tool calls into the exact same governed invocation lifecycle."""

    def __init__(self, dispatcher: UnifiedInvocationDispatcher) -> None:
        self.dispatcher = dispatcher

    def invoke_tool(self, tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(arguments, dict):
            return InvocationResult(
                invocation_id="inv-invalid-mcp",
                origin=InvocationOrigin.MCP,
                capability_id=tool_name,
                status=InvocationStatus.FAILED,
                exit_code=1,
                error=InvocationError(code="INVALID_MCP_ARGUMENTS", message="arguments must be a dict."),
            ).model_dump(mode="json")

        # Reject any privileged override fields injected via MCP arguments
        forbidden_keys = {"human_approved", "approved", "bypass_gov", "force"}
        if forbidden_keys.intersection(arguments.keys()):
            return InvocationResult(
                invocation_id="inv-mcp-override",
                origin=InvocationOrigin.MCP,
                capability_id=tool_name,
                status=InvocationStatus.DENIED,
                exit_code=1,
                error=InvocationError(
                    code="FORBIDDEN_MCP_OVERRIDE_FIELD",
                    message="MCP arguments cannot supply approval or bypass fields.",
                ),
            ).model_dump(mode="json")

        try:
            req = InvocationRequest(
                origin=InvocationOrigin.MCP,
                capability_id=tool_name,
                parameters=dict(arguments.get("parameters", {})),
                task_id=arguments.get("task_id"),
                context_query=arguments.get("context_query"),
                idempotency_key=arguments.get("idempotency_key"),
                approval_request_id=arguments.get("approval_request_id"),
                evidence_ids=list(arguments.get("evidence_ids", [])),
                timeout_seconds=float(arguments.get("timeout_seconds", 30.0)),
                cancelled=bool(arguments.get("cancelled", False)),
                identity=InvocationIdentity(
                    actor_id=str(arguments.get("actor_id", "mcp-agent")),
                    claimed_principal_type=PrincipalType(
                        arguments.get("principal_type", PrincipalType.AGENT.value)
                    ),
                ),
            )
        except (ValidationError, TypeError, ValueError) as exc:
            return InvocationResult(
                invocation_id="inv-invalid-mcp",
                origin=InvocationOrigin.MCP,
                capability_id=tool_name,
                status=InvocationStatus.FAILED,
                exit_code=1,
                error=InvocationError(code="INVALID_MCP_ARGUMENTS", message=str(exc)),
            ).model_dump(mode="json")
        return self.dispatcher.dispatch(req).model_dump(mode="json")


def _build_sandbox_inspect_source(root: Path, req: InvocationRequest) -> str:
    rel_path = str(req.parameters.get("target_path", ""))
    ws_root = str(root)
    return (
        "import hashlib, json, os, re\n"
        "from pathlib import Path\n"
        f"ws = Path({ws_root!r}).resolve()\n"
        f"rel = {rel_path!r}\n"
        "p = (ws / rel).resolve()\n"
        "p.relative_to(ws)\n"
        "data = p.read_bytes()\n"
        "text = data.decode('utf-8', errors='replace')\n"
        "code_lines = [ln for ln in text.splitlines() if not ln.lstrip().startswith(('*', '//', '/*'))]\n"
        "code_body = '\\n'.join(code_lines)\n"
        "print(json.dumps({\n"
        "  'pid': os.getpid(),\n"
        "  'relative_path': rel,\n"
        "  'bytes': len(data),\n"
        "  'sha256': hashlib.sha256(data).hexdigest(),\n"
        "  'has_suppress': '@Suppress' in code_body,\n"
        "  'has_float_double': bool(re.search(r'\\b(Float|Double)\\b', code_body)),\n"
        "}))\n"
    )


def build_default_dispatcher(project_root: Path) -> UnifiedInvocationDispatcher:
    """Builds the canonical UniGov UnifiedInvocationDispatcher with built-in capabilities."""
    root = Path(project_root).resolve()
    registry = CapabilityRegistry()

    def _status_handler(req: InvocationRequest, ctx: dict[str, Any]) -> dict[str, Any]:
        db_path = root / ".unigov" / "state.db"
        return {"project_root": str(root), "db_exists": db_path.exists(), "origin": req.origin.value}

    def _ready_tasks_handler(req: InvocationRequest, ctx: dict[str, Any]) -> dict[str, Any]:
        import sqlite3

        db_path = root / ".unigov" / "state.db"
        if not db_path.exists():
            return {"tasks": [], "reason": "state.db not found"}
        conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
        try:
            rows = conn.execute("SELECT task_id, title, status FROM tasks WHERE status IN ('READY', 'IN_PROGRESS') ORDER BY task_id").fetchall()
            return {"tasks": [{"id": r[0], "title": r[1], "status": r[2]} for r in rows]}
        finally:
            conn.close()

    def _governed_action_handler(req: InvocationRequest, ctx: dict[str, Any]) -> dict[str, Any]:
        return {
            "executed": True,
            "action": req.parameters.get("action", "unspecified"),
            "governance_decision_id": ctx.get("governance", {}).get("decision_id"),
        }

    for spec in (
        CapabilitySpec(capability_id="unigov.status", description="Read-only project governance status.", handler=_status_handler, requires_human_approval=False),
        CapabilitySpec(capability_id="unigov.ready_tasks", description="List READY and IN_PROGRESS tasks from .unigov/state.db.", handler=_ready_tasks_handler, requires_human_approval=False),
        CapabilitySpec(capability_id="unigov.governed.action", description="High-risk governed action requiring verified human approval.", handler=_governed_action_handler, requires_human_approval=True, required_params=["action"]),
        CapabilitySpec(capability_id="unigov.sandbox.inspect", description="Inspect and hash a workspace file inside UniExec Bubblewrap sandbox.", execution_mode="SANDBOX_REQUIRED", sandbox_source_builder=lambda r: _build_sandbox_inspect_source(root, r), requires_human_approval=False, required_params=["target_path"], timeout_seconds=10.0),
        CapabilitySpec(capability_id="uniretail.gradle.test", description="Run targeted Gradle unit tests inside UniExec Bubblewrap JVM/Android SDK sandbox.", execution_mode="SANDBOX_GRADLE", gradle_args_builder=lambda r: [":app:testDebugUnitTest", *[arg for p in r.parameters.get("test_filters", []) for arg in ("--tests", str(p))]], requires_human_approval=False, timeout_seconds=300.0),
        CapabilitySpec(capability_id="uniretail.gradle.assemble", description="Assemble Android debug APK inside UniExec Bubblewrap JVM/Android SDK sandbox.", execution_mode="SANDBOX_GRADLE", gradle_args_builder=lambda r: [":app:assembleDebug"], requires_human_approval=False, timeout_seconds=600.0),
    ):
        registry.register(spec)
    return UnifiedInvocationDispatcher(project_root=root, registry=registry)
