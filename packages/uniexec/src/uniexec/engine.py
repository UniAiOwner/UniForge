"""Policy-gated execution orchestration with a fail-closed backend boundary."""
from __future__ import annotations

from math import isfinite

from uniexec.audit import AuditSink, InMemoryAuditSink, new_event_id
from uniexec.backend import BackendResult, ExecutionBackend
from uniexec.models import AuditRecord, ExecutionRequest, ExecutionResult, ExecutionStatus
from uniexec.policy import PolicyBroker, PolicyContext
from uniexec.session import ExecutionSession, ExecutionSessionManager


class UniExecEngine:
    """Coordinates policy, host session lifecycle, backend execution, and audit.

    A backend is mandatory for execution. The default engine is intentionally
    non-executing until a verified isolation backend is explicitly injected.
    """

    def __init__(
        self,
        policy_broker: PolicyBroker | None = None,
        backend: ExecutionBackend | None = None,
        audit_sink: AuditSink | None = None,
        session_manager: ExecutionSessionManager | None = None,
    ) -> None:
        self.policy_broker = policy_broker or PolicyBroker()
        self.backend = backend
        self.audit_sink = audit_sink or InMemoryAuditSink()
        if session_manager is not None and not session_manager.is_bound_to(self.audit_sink):
            raise ValueError("engine and session manager must share the same audit sink")
        self.session_manager = session_manager

    def execute(
        self,
        request: ExecutionRequest,
        context: PolicyContext,
        *,
        scope_by_capability: dict[str, str] | None = None,
    ) -> ExecutionResult:
        decision = self.policy_broker.evaluate(request, context)
        if not decision.allowed:
            self._audit(request, "POLICY_DECISION", decision.decision_id, decision.effect.value)
            return ExecutionResult(
                status=ExecutionStatus.BLOCKED,
                task_id=request.task_id,
                decision_id=decision.decision_id,
                error_code=decision.effect.value,
                error_message="; ".join(decision.reasons),
            )

        if self.backend is None:
            self._audit(request, "EXECUTION_DENIED", decision.decision_id, "NO_VERIFIED_BACKEND")
            return ExecutionResult(
                status=ExecutionStatus.BLOCKED,
                task_id=request.task_id,
                decision_id=decision.decision_id,
                error_code="NO_VERIFIED_BACKEND",
                error_message="No verified isolation backend is configured; execution was not started.",
            )

        if self.session_manager is None and (
            scope_by_capability or decision.granted_capabilities
        ):
            self._audit(request, "EXECUTION_DENIED", decision.decision_id, "SESSION_MANAGER_REQUIRED")
            return ExecutionResult(
                status=ExecutionStatus.BLOCKED,
                task_id=request.task_id,
                decision_id=decision.decision_id,
                error_code="SESSION_MANAGER_REQUIRED",
                error_message="Capability scopes require a configured host session manager.",
            )

        session: ExecutionSession | None = None
        if self.session_manager is not None:
            try:
                session = self.session_manager.open(
                    request,
                    decision,
                    scope_by_capability if scope_by_capability is not None else {},
                )
                session.activate()
            except Exception:  # noqa: BLE001 - session setup is a fail-closed trust boundary
                cleanup_failed = False
                if session is not None:
                    try:
                        session.close()
                    except Exception:  # noqa: BLE001 - preserve the original setup failure
                        cleanup_failed = True
                outcome = "SESSION_START_CLEANUP_FAILED" if cleanup_failed else "SESSION_START_FAILED"
                self._audit(request, "EXECUTION_FINISHED", decision.decision_id, outcome)
                return ExecutionResult(
                    status=ExecutionStatus.ERROR,
                    task_id=request.task_id,
                    decision_id=decision.decision_id,
                    error_code="SESSION_START_FAILED",
                    error_message="Host execution session could not be safely started.",
                )

        execution_result: ExecutionResult | None = None
        outcome = "CANCELLED_OR_ABORTED"
        closed_ok = False
        try:
            try:
                session_executor = getattr(self.backend, "execute_with_session", None)
                if session is not None and callable(session_executor):
                    result = session_executor(request, session)
                else:
                    result = self.backend.execute(request)
                if not isinstance(result, BackendResult):
                    raise TypeError("Backend returned an invalid result contract")
                if not isinstance(result.stdout, str) or not isinstance(result.stderr, str):
                    raise TypeError("Backend output streams must be text")
                if not isinstance(result.duration_ms, (int, float)) or not isfinite(result.duration_ms) or result.duration_ms < 0:
                    raise ValueError("Backend duration must be finite and non-negative")
            except TimeoutError:
                outcome = "TIMEOUT"
                execution_result = ExecutionResult(
                    status=ExecutionStatus.TIMEOUT,
                    task_id=request.task_id,
                    decision_id=decision.decision_id,
                    error_code="EXECUTION_TIMEOUT",
                    error_message="Execution exceeded its enforced time budget.",
                )
            except Exception:  # noqa: BLE001 - isolate backend failures at the supervisor boundary
                outcome = "BACKEND_ERROR"
                execution_result = ExecutionResult(
                    status=ExecutionStatus.ERROR,
                    task_id=request.task_id,
                    decision_id=decision.decision_id,
                    error_code="BACKEND_ERROR",
                    error_message="Execution backend failed; internal exception details were withheld.",
                )
            else:
                outcome = "SUCCESS"
                execution_result = ExecutionResult(
                    status=ExecutionStatus.SUCCESS,
                    task_id=request.task_id,
                    decision_id=decision.decision_id,
                    stdout=result.stdout,
                    stderr=result.stderr,
                    value=result.value,
                    duration_ms=result.duration_ms,
                )
        finally:
            if session is not None:
                try:
                    session.close()
                    closed_ok = True
                except Exception:  # noqa: BLE001 - failed session teardown must not be reported as success
                    outcome = "SESSION_CLOSE_FAILED"
                    execution_result = ExecutionResult(
                        status=ExecutionStatus.ERROR,
                        task_id=request.task_id,
                        decision_id=decision.decision_id,
                        error_code="SESSION_CLOSE_FAILED",
                        error_message="Host execution session could not be safely closed.",
                    )
            else:
                closed_ok = True
            self._audit(request, "EXECUTION_FINISHED", decision.decision_id, outcome)

        assert execution_result is not None and closed_ok or outcome == "SESSION_CLOSE_FAILED"
        return execution_result

    def _audit(self, request: ExecutionRequest, event_type: str, decision_id: str | None, outcome: str) -> None:
        self.audit_sink.append(AuditRecord(
            event_id=new_event_id(),
            task_id=request.task_id,
            actor_id=request.actor_id,
            event_type=event_type,
            policy_version=self.policy_broker.policy.version,
            decision_id=decision_id,
            outcome=outcome,
        ))
