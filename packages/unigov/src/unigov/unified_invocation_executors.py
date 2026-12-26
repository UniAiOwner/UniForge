"""Execution backends (Bubblewrap Python, Bubblewrap Gradle, Host) for UnifiedInvocationDispatcher."""

from __future__ import annotations

import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FuturesTimeoutError
from pathlib import Path
from typing import Any

from .unified_invocation_models import (
    CapabilitySpec,
    InvocationError,
    InvocationRequest,
    InvocationResult,
    InvocationStatus,
)


class _UnifiedExecutionMixin:
    """Isolated execution backend dispatchers for UnifiedInvocationDispatcher."""

    def _execute_capability(
        self,
        req: InvocationRequest,
        cap: CapabilitySpec,
        *,
        turn_id: str,
        gov_res: dict[str, Any],
        ctx_diag: dict[str, Any],
        eff_timeout: float,
        corr_id: str,
        bus_events: list[str],
        lease_acquired: bool,
    ) -> tuple[dict[str, Any] | None, str, dict[str, Any], InvocationResult | None]:
        """Run capability via SANDBOX_REQUIRED, SANDBOX_GRADLE, or HOST."""
        exec_mode_used = "NONE"
        sbx_evidence: dict[str, Any] = {}
        handler_out: dict[str, Any] = {}
        if cap.execution_mode == "SANDBOX_REQUIRED":
            if not self.sandbox_enabled:
                return None, exec_mode_used, sbx_evidence, self._finalize(
                    req,
                    turn_id=turn_id,
                    status=InvocationStatus.FAILED,
                    exit_code=1,
                    gov_outcome=gov_res,
                    ctx_diag=ctx_diag,
                    execution_mode_used="NONE",
                    error=InvocationError(
                        code="SANDBOX_UNAVAILABLE",
                        message="Sandbox execution is required but disabled; host fallback is prohibited.",
                    ),
                )
            if cap.sandbox_source_builder is None:
                return None, exec_mode_used, sbx_evidence, self._finalize(
                    req,
                    turn_id=turn_id,
                    status=InvocationStatus.FAILED,
                    exit_code=1,
                    gov_outcome=gov_res,
                    ctx_diag=ctx_diag,
                    execution_mode_used="NONE",
                    error=InvocationError(
                        code="SANDBOX_SOURCE_MISSING",
                        message="SANDBOX_REQUIRED capability lacks sandbox_source_builder.",
                    ),
                )
            try:
                from uniexec.models import ExecutionRequest as UniExecRequest
                from uniexec.models import ExecutionStatus as UniExecStatus
                from uniexec.platforms.linux import (
                    LinuxBubblewrapBackend,
                    LinuxSandboxConfig,
                )
                from uniexec.policy import PolicyContext as UniExecPolicyContext
                from uniexec.runtime import (
                    build_default_compat_engine,
                    discover_delegated_cgroup_parent,
                )

                sbx_timeout = min(eff_timeout, 10.0)
                if self.sandbox_backend_factory is not None:
                    backend = self.sandbox_backend_factory(self.project_root, sbx_timeout)
                else:
                    cg = discover_delegated_cgroup_parent()
                    backend = LinuxBubblewrapBackend(
                        LinuxSandboxConfig(
                            cgroup_parent=cg,
                            python_executable="/usr/bin/python3",
                            allow_unverified_for_testing=False,
                            trust_mode="VERIFIED_LOCAL",
                            workspace_ro_dir=str(self.project_root),
                            max_timeout_seconds=sbx_timeout,
                        )
                    )
                preflight = backend.preflight()
                if not preflight.ready:
                    failed_checks = [f"{c.name}: {c.detail}" for c in preflight.failures]
                    return None, exec_mode_used, sbx_evidence, self._finalize(
                        req,
                        turn_id=turn_id,
                        status=InvocationStatus.FAILED,
                        exit_code=1,
                        gov_outcome=gov_res,
                        ctx_diag=ctx_diag,
                        execution_mode_used="NONE",
                        sandbox_evidence={"preflight_ready": False, "failures": failed_checks},
                        error=InvocationError(
                            code="SANDBOX_PREFLIGHT_FAILED",
                            message="; ".join(failed_checks) or "Sandbox preflight failed; host fallback prohibited.",
                        ),
                        corr_id=corr_id,
                        bus_events=bus_events,
                        lease_acquired=lease_acquired,
                    )
                ws_hash = hashlib.sha256(str(self.project_root).encode("utf-8")).hexdigest()[:12]
                state_dir = Path.home() / ".unicortex" / "uniexec_state" / ws_hash
                compat = build_default_compat_engine(
                    state_dir=state_dir,
                    workspace_root=self.project_root,
                    backend=backend,
                )
                src = cap.sandbox_source_builder(req)
                ux_res = compat.engine.execute(
                    UniExecRequest(
                        source=src,
                        actor_id=req.identity.actor_id,
                        task_id=req.task_id or req.invocation_id,
                        timeout_seconds=sbx_timeout,
                    ),
                    UniExecPolicyContext(
                        actor_id=req.identity.actor_id,
                        task_id=req.task_id or req.invocation_id,
                    ),
                )
            except (ImportError, OSError, RuntimeError, ValueError, TypeError) as exc:
                return None, exec_mode_used, sbx_evidence, self._finalize(
                    req,
                    turn_id=turn_id,
                    status=InvocationStatus.FAILED,
                    exit_code=1,
                    gov_outcome=gov_res,
                    ctx_diag=ctx_diag,
                    execution_mode_used="NONE",
                    error=InvocationError(code="SANDBOX_INIT_ERROR", message=str(exc)),
                    corr_id=corr_id,
                    bus_events=bus_events,
                    lease_acquired=lease_acquired,
                )

            exec_mode_used = "SANDBOX_BWRAP"
            sbx_evidence = {
                "backend": type(backend).__name__,
                "decision_id": ux_res.decision_id,
                "duration_ms": ux_res.duration_ms,
                "status": ux_res.status.value,
                "workspace_ro_dir": str(self.project_root),
            }
            if ux_res.status == UniExecStatus.TIMEOUT:
                return None, exec_mode_used, sbx_evidence, self._finalize(
                    req,
                    turn_id=turn_id,
                    status=InvocationStatus.TIMED_OUT,
                    exit_code=124,
                    gov_outcome=gov_res,
                    ctx_diag=ctx_diag,
                    execution_mode_used=exec_mode_used,
                    sandbox_evidence=sbx_evidence,
                    error=InvocationError(
                        code="EXECUTION_TIMEOUT",
                        message=ux_res.error_message or f"Sandbox execution timed out after {eff_timeout}s.",
                        retryable=True,
                    ),
                    corr_id=corr_id,
                    bus_events=bus_events,
                    lease_acquired=lease_acquired,
                )
            if ux_res.status == UniExecStatus.BLOCKED:
                return None, exec_mode_used, sbx_evidence, self._finalize(
                    req,
                    turn_id=turn_id,
                    status=InvocationStatus.DENIED,
                    exit_code=1,
                    gov_outcome=gov_res,
                    ctx_diag=ctx_diag,
                    execution_mode_used=exec_mode_used,
                    sandbox_evidence=sbx_evidence,
                    error=InvocationError(
                        code=ux_res.error_code or "SANDBOX_BLOCKED",
                        message=ux_res.error_message or "Execution blocked by UniExec policy.",
                    ),
                )
            if ux_res.status != UniExecStatus.SUCCESS:
                return None, exec_mode_used, sbx_evidence, self._finalize(
                    req,
                    turn_id=turn_id,
                    status=InvocationStatus.FAILED,
                    exit_code=1,
                    gov_outcome=gov_res,
                    ctx_diag=ctx_diag,
                    execution_mode_used=exec_mode_used,
                    sandbox_evidence=sbx_evidence,
                    error=InvocationError(
                        code=ux_res.error_code or "SANDBOX_EXECUTION_ERROR",
                        message=ux_res.error_message or ux_res.stderr or "Sandbox execution failed.",
                    ),
                )
            parsed_out: dict[str, Any] = {"stdout": ux_res.stdout, "stderr": ux_res.stderr}
            try:
                maybe_json = json.loads(ux_res.stdout.strip())
                if isinstance(maybe_json, dict):
                    parsed_out = maybe_json
            except (json.JSONDecodeError, TypeError, ValueError) as exc:
                parsed_out["stdout_parse_error"] = str(exc)
            handler_out = parsed_out
        elif cap.execution_mode == "SANDBOX_GRADLE":
            if not self.sandbox_enabled:
                return None, exec_mode_used, sbx_evidence, self._finalize(
                    req,
                    turn_id=turn_id,
                    status=InvocationStatus.FAILED,
                    exit_code=1,
                    gov_outcome=gov_res,
                    ctx_diag=ctx_diag,
                    execution_mode_used="NONE",
                    corr_id=corr_id,
                    bus_events=bus_events,
                    lease_acquired=lease_acquired,
                    error=InvocationError(
                        code="SANDBOX_UNAVAILABLE",
                        message="Gradle sandbox execution is required but disabled; host fallback prohibited.",
                    ),
                )
            if cap.gradle_args_builder is None:
                return None, exec_mode_used, sbx_evidence, self._finalize(
                    req,
                    turn_id=turn_id,
                    status=InvocationStatus.FAILED,
                    exit_code=1,
                    gov_outcome=gov_res,
                    ctx_diag=ctx_diag,
                    execution_mode_used="NONE",
                    corr_id=corr_id,
                    bus_events=bus_events,
                    lease_acquired=lease_acquired,
                    error=InvocationError(code="GRADLE_ARGS_MISSING", message="SANDBOX_GRADLE capability lacks gradle_args_builder."),
                )
            from uniexec.platforms.jvm_gradle import JvmGradleBubblewrapRunner

            gradle_runner = JvmGradleBubblewrapRunner(project_root=self.project_root, timeout_seconds=eff_timeout)
            ok_pf, pf_failures = gradle_runner.preflight()
            if not ok_pf:
                return None, exec_mode_used, sbx_evidence, self._finalize(
                    req,
                    turn_id=turn_id,
                    status=InvocationStatus.FAILED,
                    exit_code=1,
                    gov_outcome=gov_res,
                    ctx_diag=ctx_diag,
                    execution_mode_used="NONE",
                    sandbox_evidence={"preflight_ready": False, "failures": pf_failures},
                    corr_id=corr_id,
                    bus_events=bus_events,
                    lease_acquired=lease_acquired,
                    error=InvocationError(code="SANDBOX_PREFLIGHT_FAILED", message="; ".join(pf_failures)),
                )
            g_args = cap.gradle_args_builder(req)
            g_res = gradle_runner.run_gradle(g_args, timeout_seconds=eff_timeout)
            exec_mode_used = "SANDBOX_GRADLE_BWRAP"
            sbx_evidence = {
                "backend": g_res.backend_name,
                "duration_ms": g_res.duration_ms,
                "exit_code": g_res.exit_code,
                "gradle_args": g_args,
            }
            if g_res.timed_out:
                return None, exec_mode_used, sbx_evidence, self._finalize(
                    req,
                    turn_id=turn_id,
                    status=InvocationStatus.TIMED_OUT,
                    exit_code=124,
                    gov_outcome=gov_res,
                    ctx_diag=ctx_diag,
                    execution_mode_used=exec_mode_used,
                    sandbox_evidence=sbx_evidence,
                    corr_id=corr_id,
                    bus_events=bus_events,
                    lease_acquired=lease_acquired,
                    error=InvocationError(code="EXECUTION_TIMEOUT", message=g_res.error_message or "Gradle timed out", retryable=True),
                )
            if not g_res.passed:
                return None, exec_mode_used, sbx_evidence, self._finalize(
                    req,
                    turn_id=turn_id,
                    status=InvocationStatus.FAILED,
                    exit_code=g_res.exit_code,
                    output={"stdout": g_res.stdout[-2000:], "stderr": g_res.stderr[-2000:]},
                    gov_outcome=gov_res,
                    ctx_diag=ctx_diag,
                    execution_mode_used=exec_mode_used,
                    sandbox_evidence=sbx_evidence,
                    corr_id=corr_id,
                    bus_events=bus_events,
                    lease_acquired=lease_acquired,
                    error=InvocationError(code=g_res.error_code or "GRADLE_BUILD_FAILED", message=g_res.error_message or "Gradle failed"),
                )
            handler_out = {"passed": True, "exit_code": g_res.exit_code, "stdout_tail": g_res.stdout[-1000:]}
        else:
            if cap.handler is None:
                return None, exec_mode_used, sbx_evidence, self._finalize(
                    req,
                    turn_id=turn_id,
                    status=InvocationStatus.FAILED,
                    exit_code=1,
                    gov_outcome=gov_res,
                    ctx_diag=ctx_diag,
                    error=InvocationError(code="HANDLER_MISSING", message="Capability has no host handler."),
                )
            exec_mode_used = "HOST"
            try:
                with ThreadPoolExecutor(max_workers=1) as pool:
                    fut = pool.submit(cap.handler, req, {"governance": gov_res, "context": ctx_diag})
                    handler_out = fut.result(timeout=eff_timeout)
            except FuturesTimeoutError:
                return None, exec_mode_used, sbx_evidence, self._finalize(
                    req,
                    turn_id=turn_id,
                    status=InvocationStatus.TIMED_OUT,
                    exit_code=124,
                    gov_outcome=gov_res,
                    ctx_diag=ctx_diag,
                    execution_mode_used=exec_mode_used,
                    error=InvocationError(
                        code="EXECUTION_TIMEOUT",
                        message=f"Capability timed out after {eff_timeout}s.",
                        retryable=True,
                    ),
                    corr_id=corr_id,
                    bus_events=bus_events,
                    lease_acquired=lease_acquired,
                )
            except (ImportError, OSError, RuntimeError, ValueError, TypeError) as exc:
                return None, exec_mode_used, sbx_evidence, self._finalize(
                    req,
                    turn_id=turn_id,
                    status=InvocationStatus.FAILED,
                    exit_code=1,
                    gov_outcome=gov_res,
                    ctx_diag=ctx_diag,
                    execution_mode_used=exec_mode_used,
                    error=InvocationError(code="EXECUTION_ERROR", message=str(exc)),
                    corr_id=corr_id,
                    bus_events=bus_events,
                    lease_acquired=lease_acquired,
                )
        return handler_out, exec_mode_used, sbx_evidence, None
