"""Default-deny policy evaluation. This module authorizes; it never executes code."""
from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from math import isfinite
from uuid import uuid4

from uniexec2.models import ExecutionRequest


class DecisionEffect(StrEnum):
    ALLOW = "ALLOW"
    DENY = "DENY"
    REQUIRE_APPROVAL = "REQUIRE_APPROVAL"


DEFAULT_CAPABILITIES = frozenset({"workspace.read"})

HIGH_IMPACT_CAPABILITIES = frozenset({
    "workspace.write", "network.egress", "memory.write",
    "event.publish", "lease.acquire", "lease.release",
})


@dataclass(frozen=True, slots=True)
class ExecutionPolicy:
    version: str = "2.0.0-policy.1"
    allowed_capabilities: frozenset[str] = DEFAULT_CAPABILITIES
    approval_required_capabilities: frozenset[str] = HIGH_IMPACT_CAPABILITIES
    max_timeout_seconds: float = 10.0
    max_source_bytes: int = 256_000
    require_approval_for_execution: bool = False

    def __post_init__(self) -> None:
        if not self.version.strip():
            raise ValueError("Policy version must be non-empty")
        if not isfinite(self.max_timeout_seconds) or self.max_timeout_seconds <= 0:
            raise ValueError("Policy timeout must be finite and positive")
        if self.max_source_bytes <= 0:
            raise ValueError("Policy source limit must be positive")


@dataclass(frozen=True, slots=True)
class PolicyContext:
    actor_id: str
    task_id: str
    approved_capabilities: frozenset[str] = frozenset()
    execution_approved: bool = False


@dataclass(frozen=True, slots=True)
class PolicyDecision:
    decision_id: str
    effect: DecisionEffect
    policy_version: str
    granted_capabilities: frozenset[str] = frozenset()
    reasons: tuple[str, ...] = ()

    @property
    def allowed(self) -> bool:
        return self.effect is DecisionEffect.ALLOW


class PolicyBroker:
    """Evaluates requests against immutable policy; unknown permissions are denied."""

    def __init__(self, policy: ExecutionPolicy | None = None) -> None:
        self._policy = policy or ExecutionPolicy()

    @property
    def policy(self) -> ExecutionPolicy:
        return self._policy

    def evaluate(self, request: ExecutionRequest, context: PolicyContext) -> PolicyDecision:
        reasons: list[str] = []
        requested = request.requested_capabilities

        if not isinstance(request.source, str) or not request.source:
            reasons.append("EMPTY_OR_INVALID_SOURCE")
        else:
            try:
                source_size = len(request.source.encode("utf-8", errors="strict"))
            except UnicodeEncodeError:
                source_size = self._policy.max_source_bytes + 1
                reasons.append("SOURCE_ENCODING_INVALID")
            if request.max_source_bytes <= 0 or source_size > min(
                request.max_source_bytes, self._policy.max_source_bytes
            ):
                reasons.append("SOURCE_SIZE_LIMIT_EXCEEDED")

        if not request.actor_id.strip() or request.actor_id != context.actor_id:
            reasons.append("ACTOR_IDENTITY_MISMATCH")
        if not request.task_id.strip() or request.task_id != context.task_id:
            reasons.append("TASK_IDENTITY_MISMATCH")
        if not isfinite(request.timeout_seconds) or request.timeout_seconds <= 0 or request.timeout_seconds > self._policy.max_timeout_seconds:
            reasons.append("TIMEOUT_POLICY_VIOLATION")

        if not isinstance(requested, frozenset) or any(not isinstance(item, str) or not item for item in requested):
            reasons.append("CAPABILITY_REQUEST_INVALID")
            requested = frozenset()
        unknown_or_disallowed = requested - self._policy.allowed_capabilities
        if unknown_or_disallowed:
            reasons.append("CAPABILITY_NOT_ALLOWED:" + ",".join(sorted(unknown_or_disallowed)))

        approval_scope = requested & self._policy.approval_required_capabilities
        missing_approvals = approval_scope - context.approved_capabilities
        if missing_approvals:
            reasons.append("HUMAN_APPROVAL_REQUIRED:" + ",".join(sorted(missing_approvals)))
        if self._policy.require_approval_for_execution and not context.execution_approved:
            reasons.append("EXECUTION_APPROVAL_REQUIRED")

        if reasons:
            approval_only = all(
                reason.startswith("HUMAN_APPROVAL_REQUIRED") or reason == "EXECUTION_APPROVAL_REQUIRED"
                for reason in reasons
            )
            effect = DecisionEffect.REQUIRE_APPROVAL if approval_only else DecisionEffect.DENY
            return PolicyDecision(str(uuid4()), effect, self._policy.version, reasons=tuple(reasons))

        return PolicyDecision(
            decision_id=str(uuid4()),
            effect=DecisionEffect.ALLOW,
            policy_version=self._policy.version,
            granted_capabilities=requested,
        )