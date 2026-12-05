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
        if not isinstance(self.version, str) or not self.version.strip():
            raise ValueError("Policy version must be non-empty")
        if not isinstance(self.max_timeout_seconds, (int, float)) or isinstance(self.max_timeout_seconds, bool) or not isfinite(self.max_timeout_seconds) or self.max_timeout_seconds <= 0:
            raise ValueError("Policy timeout must be finite and positive")
        if not isinstance(self.max_source_bytes, int) or isinstance(self.max_source_bytes, bool) or self.max_source_bytes <= 0:
            raise ValueError("Policy source limit must be a positive integer")
        if not isinstance(self.allowed_capabilities, frozenset) or not all(isinstance(x, str) and x for x in self.allowed_capabilities):
            raise ValueError("Allowed capabilities must be a frozenset of non-empty strings")
        if not isinstance(self.approval_required_capabilities, frozenset) or not all(isinstance(x, str) and x for x in self.approval_required_capabilities):
            raise ValueError("Approval capabilities must be a frozenset of non-empty strings")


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
    actor_id: str = ""
    task_id: str = ""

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
        approved = context.approved_capabilities

        if not isinstance(request.source, str) or not request.source:
            reasons.append("EMPTY_OR_INVALID_SOURCE")
        else:
            try:
                source_size = len(request.source.encode("utf-8", errors="strict"))
            except UnicodeEncodeError:
                source_size = self._policy.max_source_bytes + 1
                reasons.append("SOURCE_ENCODING_INVALID")
            limit = request.max_source_bytes
            if not isinstance(limit, int) or isinstance(limit, bool) or limit <= 0:
                reasons.append("SOURCE_SIZE_LIMIT_INVALID")
            elif source_size > min(limit, self._policy.max_source_bytes):
                reasons.append("SOURCE_SIZE_LIMIT_EXCEEDED")

        if not isinstance(request.actor_id, str) or not request.actor_id.strip() or not isinstance(context.actor_id, str) or request.actor_id != context.actor_id:
            reasons.append("ACTOR_IDENTITY_MISMATCH")
        if not isinstance(request.task_id, str) or not request.task_id.strip() or not isinstance(context.task_id, str) or request.task_id != context.task_id:
            reasons.append("TASK_IDENTITY_MISMATCH")
        timeout = request.timeout_seconds
        if not isinstance(timeout, (int, float)) or isinstance(timeout, bool) or not isfinite(timeout) or timeout <= 0 or timeout > self._policy.max_timeout_seconds:
            reasons.append("TIMEOUT_POLICY_VIOLATION")

        if not isinstance(requested, frozenset) or any(not isinstance(item, str) or not item for item in requested):
            reasons.append("CAPABILITY_REQUEST_INVALID")
            requested = frozenset()
        if not isinstance(approved, frozenset) or any(not isinstance(item, str) or not item for item in approved):
            reasons.append("APPROVAL_CONTEXT_INVALID")
            approved = frozenset()
        if not isinstance(context.execution_approved, bool):
            reasons.append("APPROVAL_CONTEXT_INVALID")
            execution_approved = False
        else:
            execution_approved = context.execution_approved

        unknown_or_disallowed = requested - self._policy.allowed_capabilities
        if unknown_or_disallowed:
            reasons.append("CAPABILITY_NOT_ALLOWED:" + ",".join(sorted(unknown_or_disallowed)))
        missing_approvals = (requested & self._policy.approval_required_capabilities) - approved
        if missing_approvals:
            reasons.append("HUMAN_APPROVAL_REQUIRED:" + ",".join(sorted(missing_approvals)))
        if self._policy.require_approval_for_execution and not execution_approved:
            reasons.append("EXECUTION_APPROVAL_REQUIRED")

        if reasons:
            approval_only = all(
                reason.startswith("HUMAN_APPROVAL_REQUIRED") or reason == "EXECUTION_APPROVAL_REQUIRED"
                for reason in reasons
            )
            effect = DecisionEffect.REQUIRE_APPROVAL if approval_only else DecisionEffect.DENY
            return PolicyDecision(
                str(uuid4()),
                effect,
                self._policy.version,
                reasons=tuple(reasons),
                actor_id=request.actor_id,
                task_id=request.task_id,
            )

        return PolicyDecision(
            decision_id=str(uuid4()),
            effect=DecisionEffect.ALLOW,
            policy_version=self._policy.version,
            granted_capabilities=requested,
            actor_id=request.actor_id,
            task_id=request.task_id,
        )