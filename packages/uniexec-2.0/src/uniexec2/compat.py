"""V1 compatibility facade backed by UniExec 2.0 policy, session, and backend."""
from __future__ import annotations

import json
import sys
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any
from uuid import uuid4

from uniexec2.adapters import build_prelude_rpc_stubs
from uniexec2.audit import AuditSink
from uniexec2.backend import ExecutionBackend
from uniexec2.engine import UniExecEngine
from uniexec2.models import ExecutionRequest, ExecutionStatus
from uniexec2.platforms.linux import LinuxBubblewrapBackend
from uniexec2.policy import PolicyBroker, PolicyContext
from uniexec2.session import ExecutionSessionManager

_RESULT_MARKER = "__UNIEXEC2_RESULT__:"


@dataclass(frozen=True, slots=True)
class LegacyExecutionResult:
    """Drop-in compatibility shape for UniExec 1.x ExecutionResult."""

    status: str
    result: Any = None
    stdout: str = ""
    stderr: str = ""
    execution_time_ms: float = 0.0
    token_savings_percent: float = 0.0
    error: str | None = None


def _wrap_legacy_script(script_code: str, *, include_prelude_stubs: bool) -> str:
    prelude_block = f"{build_prelude_rpc_stubs()}\n" if include_prelude_stubs else ""
    indented = "\n".join(f"    {line}" for line in script_code.splitlines()) or "    pass"
    return (
        "import json as _u2_json\n"
        f"{prelude_block}"
        "result = None\n"
        "try:\n"
        f"{indented}\n"
        "finally:\n"
        f"    print({_RESULT_MARKER!r} + _u2_json.dumps(result, default=str))\n"
    )


def _extract_result_and_stdout(raw_stdout: str) -> tuple[Any, str]:
    lines = raw_stdout.splitlines(keepends=True)
    kept: list[str] = []
    parsed_result: Any = None
    for line in lines:
        stripped = line.rstrip("\r\n")
        if stripped.startswith(_RESULT_MARKER):
            payload = stripped[len(_RESULT_MARKER):]
            try:
                parsed_result = json.loads(payload)
            except json.JSONDecodeError:
                parsed_result = None
        else:
            kept.append(line)
    return parsed_result, "".join(kept)


class CompatUniExecEngine:
    """Presents UniExec 1.x execute/doctor methods on top of UniExecEngine."""

    def __init__(
        self,
        *,
        engine: UniExecEngine | None = None,
        policy_broker: PolicyBroker | None = None,
        backend: ExecutionBackend | None = None,
        audit_sink: AuditSink | None = None,
        session_manager: ExecutionSessionManager | None = None,
        actor_id: str = "uniforge-compat",
        include_prelude_stubs: bool = True,
    ) -> None:
        if engine is not None:
            self.engine = engine
        else:
            self.engine = UniExecEngine(
                policy_broker=policy_broker,
                backend=backend,
                audit_sink=audit_sink,
                session_manager=session_manager,
            )
        self.actor_id = actor_id
        self.include_prelude_stubs = include_prelude_stubs

    def execute(
        self,
        script_code: str,
        timeout_seconds: float = 10.0,
        *,
        task_id: str | None = None,
        requested_capabilities: frozenset[str] = frozenset(),
        approved_capabilities: frozenset[str] = frozenset(),
        scope_by_capability: Mapping[str, str] | None = None,
    ) -> LegacyExecutionResult:
        if not isinstance(script_code, str) or not script_code.strip():
            return LegacyExecutionResult(
                status="BLOCKED",
                error="Script code must be a non-empty string.",
            )
        resolved_task_id = task_id or f"compat-{uuid4().hex[:12]}"
        wrapped_source = _wrap_legacy_script(
            script_code,
            include_prelude_stubs=self.include_prelude_stubs and self.engine.session_manager is not None,
        )
        request = ExecutionRequest(
            source=wrapped_source,
            actor_id=self.actor_id,
            task_id=resolved_task_id,
            requested_capabilities=requested_capabilities,
            timeout_seconds=float(timeout_seconds),
        )
        context = PolicyContext(
            actor_id=self.actor_id,
            task_id=resolved_task_id,
            approved_capabilities=approved_capabilities,
        )
        res = self.engine.execute(
            request,
            context,
            scope_by_capability=dict(scope_by_capability) if scope_by_capability is not None else None,
        )
        if res.status == ExecutionStatus.SUCCESS:
            value, clean_stdout = _extract_result_and_stdout(res.stdout)
            return LegacyExecutionResult(
                status="SUCCESS",
                result=value,
                stdout=clean_stdout,
                stderr=res.stderr,
                execution_time_ms=res.duration_ms,
                token_savings_percent=95.0,
            )
        error_text = res.error_message or res.error_code or "Execution failed"
        return LegacyExecutionResult(
            status=res.status.value,
            result=None,
            stdout=res.stdout,
            stderr=res.stderr,
            execution_time_ms=res.duration_ms,
            error=error_text,
        )

    def doctor(self) -> dict[str, Any]:
        backend = self.engine.backend
        preflight_info: dict[str, Any] | None = None
        if isinstance(backend, LinuxBubblewrapBackend):
            report = backend.preflight()
            preflight_info = {
                "ready": report.ready,
                "failures": [c.name for c in report.failures],
            }
        micro = self.execute("result = 21 * 2", timeout_seconds=5.0)
        exec_ok = micro.status == "SUCCESS" and micro.result == 42
        return {
            "backend": type(backend).__name__ if backend is not None else "unconfigured",
            "platform": sys.platform,
            "preflight": preflight_info,
            "sandbox_micro_execution": exec_ok,
            "execution_latency_ms": micro.execution_time_ms,
            "is_healthy": exec_ok and (preflight_info["ready"] if preflight_info is not None else True),
        }


def get_compat_engine(
    *,
    backend: ExecutionBackend | None = None,
    policy_broker: PolicyBroker | None = None,
    session_manager: ExecutionSessionManager | None = None,
) -> CompatUniExecEngine:
    """Create a fail-closed V1-compatible engine wrapper around UniExec 2.0."""
    return CompatUniExecEngine(
        backend=backend,
        policy_broker=policy_broker,
        session_manager=session_manager,
    )
