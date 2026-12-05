"""Policy-gated execution orchestration with a fail-closed backend boundary."""
from __future__ import annotations

from math import isfinite

from uniexec2.audit import AuditSink, InMemoryAuditSink, new_event_id
from uniexec2.backend import BackendResult, ExecutionBackend
from uniexec2.models import AuditRecord, ExecutionRequest, ExecutionResult, ExecutionStatus
from uniexec2.policy import PolicyBroker, PolicyContext


class UniExecEngine:
    """Coordinates validation, authorization, backend invocation, and audit events.

    A backend is mandatory for execution. The default engine is intentionally
    non-executing until a verified isolation backend is explicitly injected.
    """

    def __init__(
        self,
        policy_broker: PolicyBroker | None = None,
        backend: ExecutionBackend | None = None,
        audit_sink: AuditSink | None = None,
    ) -> None:
        self.policy_broker = policy_broker or PolicyBroker()
        self.backend = backend
        self.audit_sink = audit_sink or InMemoryAuditSink()

    def execute(self, request: ExecutionRequest, context: PolicyContext) -> ExecutionResult:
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

        try:
            result = self.backend.execute(request)
            if not isinstance(result, BackendResult):
                raise TypeError("Backend returned an invalid result contract")
            if not isinstance(result.stdout, str) or not isinstance(result.stderr, str):
                raise TypeError("Backend output streams must be text")
            if not isinstance(result.duration_ms, (int, float)) or not isfinite(result.duration_ms) or result.duration_ms < 0:
                raise ValueError("Backend duration must be finite and non-negative")
        except TimeoutError:
            self._audit(request, "EXECUTION_FINISHED", decision.decision_id, "TIMEOUT")
            return ExecutionResult(
                status=ExecutionStatus.TIMEOUT, task_id=request.task_id,
                decision_id=decision.decision_id, error_code="EXECUTION_TIMEOUT",
                error_message="Execution exceeded its enforced time budget.",
            )
        except Exception:  # noqa: BLE001 - isolate backend failures at the supervisor boundary
            self._audit(request, "EXECUTION_FINISHED", decision.decision_id, "BACKEND_ERROR")
            return ExecutionResult(
                status=ExecutionStatus.ERROR, task_id=request.task_id,
                decision_id=decision.decision_id, error_code="BACKEND_ERROR",
                error_message="Execution backend failed; internal exception details were withheld.",
            )

        self._audit(request, "EXECUTION_FINISHED", decision.decision_id, "SUCCESS")
        return ExecutionResult(
            status=ExecutionStatus.SUCCESS,
            task_id=request.task_id,
            decision_id=decision.decision_id,
            stdout=result.stdout,
            stderr=result.stderr,
            value=result.value,
            duration_ms=result.duration_ms,
        )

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