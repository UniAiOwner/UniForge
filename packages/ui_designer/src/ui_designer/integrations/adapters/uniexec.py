"""P6-WS08: UniExec isolated execution adapter (never fakes sandbox execution)."""

from __future__ import annotations

from pathlib import Path

from ui_designer.integrations.adapters._base import BasePillarAdapter, module_available, resolve_pillar_symbol
from ui_designer.integrations.contracts import (
    IntegrationCapability,
    IntegrationRequest,
    IntegrationResponse,
    PillarOperationalState,
)
from ui_designer.integrations.errors import IntegrationErrorCode


class UniExecAdapter(BasePillarAdapter):
    """Wraps uniexec.runtime without falling back to unisolated local subprocesses."""

    pillar_id = "uniexec"
    adapter_id = "uniexec-sandbox-adapter"
    supported_operations = ("inspect_sandbox", "execute_manifest")
    required_permissions = ("exec.sandbox",)

    def capability(self) -> IntegrationCapability:
        avail = module_available("uniexec.runtime")
        return self._make_capability(
            available=avail,
            operational=avail,
            state=PillarOperationalState.LIVE_OPERATIONAL if avail else PillarOperationalState.UNAVAILABLE,
            limitations=["Isolated execution uses UniExec Compatibility Engine; never falls back to raw shell."],
            health_status="HEALTHY" if avail else "UNAVAILABLE",
        )

    def invoke(self, request: IntegrationRequest) -> IntegrationResponse:
        invalid = self._validate_request(request)
        if invalid:
            return invalid

        try:
            ExecutionRequest = resolve_pillar_symbol("uniexec", "ExecutionRequest")
            PolicyContext = resolve_pillar_symbol("uniexec", "PolicyContext")
            build_default_compat_engine = resolve_pillar_symbol("uniexec.runtime", "build_default_compat_engine")
        except (ImportError, OSError, RuntimeError, AttributeError) as exc:
            return self._error(request, IntegrationErrorCode.TARGET_UNAVAILABLE, f"UniExec unavailable: {exc}")

        if request.operation == "inspect_sandbox":
            return self._ok(request, result={"sandbox_available": True, "backend": "CompatUniExecEngine"})

        action = str(request.payload.get("action", "")).strip()
        if not action:
            return self._error(request, IntegrationErrorCode.CONTRACT_INVALID, "Explicit manifest action is required")
        if not request.policy_context.get("sandbox_allowed", True):
            return self._error(request, IntegrationErrorCode.POLICY_REJECTED, "Sandbox policy rejected execution request")

        ws_root = Path(str(request.payload.get("workspace_root") or ".")).resolve()
        state_dir = Path(str(request.payload.get("state_dir") or (ws_root / ".uniexec_state"))).resolve()
        try:
            engine = build_default_compat_engine(state_dir=state_dir, workspace_root=ws_root)
            req_obj = ExecutionRequest(
                request_id=request.request_id,
                action=action,
                args=dict(request.payload.get("args") or {}),
                timeout_seconds=int(request.payload.get("timeout_seconds", 30)),
            )
            ctx = PolicyContext(
                actor=str(request.policy_context.get("actor", "ui_designer")),
                correlation_id=request.correlation_id,
            )
            res = engine.execute(req_obj, ctx)
        except Exception as exc:
            return self._error(
                request,
                IntegrationErrorCode.EXECUTION_FAILED,
                f"UniExec isolated execution rejected or failed: {type(exc).__name__}: {exc}",
            )
        status_val = str(getattr(res, "status", "UNKNOWN"))
        if "FAIL" in status_val.upper() or "DENIED" in status_val.upper():
            return self._error(request, IntegrationErrorCode.EXECUTION_FAILED, f"UniExec status={status_val}", result={"status": status_val})
        return self._ok(request, result={"status": status_val}, evidence_refs=[f"uniexec:{request.request_id}"])
