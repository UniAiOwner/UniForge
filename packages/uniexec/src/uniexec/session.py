"""Host-managed execution sessions for task-scoped capability dispatch.

Session objects remain in trusted host code. Grant tokens are never returned
from the public session API or passed to the untrusted workload.
"""
from __future__ import annotations

from collections.abc import Mapping
from enum import StrEnum
from threading import RLock
from types import TracebackType
from typing import Any, Self
from uuid import uuid4

from uniexec.audit import AuditSink, new_event_id
from uniexec.broker import CapabilityBroker
from uniexec.capabilities import CapabilityAuthority, CapabilityError, CapabilityGrant
from uniexec.models import AuditRecord, ExecutionRequest
from uniexec.policy import PolicyDecision


class ExecutionSessionState(StrEnum):
    CREATED = "CREATED"
    ACTIVE = "ACTIVE"
    CLOSING = "CLOSING"
    CLOSED = "CLOSED"
    FAILED = "FAILED"


class ExecutionSession:
    """A task-bound host session that serializes dispatch against closure."""

    def __init__(
        self,
        *,
        session_id: str,
        actor_id: str,
        task_id: str,
        decision_id: str,
        grants: tuple[CapabilityGrant, ...],
        authority: CapabilityAuthority,
        broker: CapabilityBroker,
        audit_sink: AuditSink,
        policy_version: str,
    ) -> None:
        self._session_id = session_id
        self._actor_id = actor_id
        self._task_id = task_id
        self._decision_id = decision_id
        self._grants = {grant.capability: grant for grant in grants}
        self._authority = authority
        self._broker = broker
        self._audit_sink = audit_sink
        self._policy_version = policy_version
        self._state = ExecutionSessionState.CREATED
        self._in_flight_dispatches = 0
        self._lock = RLock()

    @property
    def session_id(self) -> str:
        return self._session_id

    @property
    def actor_id(self) -> str:
        return self._actor_id

    @property
    def task_id(self) -> str:
        return self._task_id

    @property
    def decision_id(self) -> str:
        return self._decision_id

    @property
    def state(self) -> ExecutionSessionState:
        with self._lock:
            return self._state

    @property
    def granted_capabilities(self) -> frozenset[str]:
        """Return capability names only; signed grant tokens remain private."""
        return frozenset(self._grants)

    def activate(self) -> None:
        with self._lock:
            if self._state is not ExecutionSessionState.CREATED:
                raise CapabilityError("only a newly created session can be activated")
            self._audit("SESSION_ACTIVATED")
            self._state = ExecutionSessionState.ACTIVE

    def dispatch(
        self,
        action_id: str,
        arguments: Mapping[str, Any],
        *,
        now: int | None = None,
    ) -> Any:
        """Dispatch using session-bound identity; callers cannot supply actor/task."""
        with self._lock:
            if self._state is not ExecutionSessionState.ACTIVE:
                raise CapabilityError("execution session is not active")
            capability = self._broker.required_capability(action_id)
            grant = self._grants.get(capability)
            if grant is None:
                raise CapabilityError("execution session does not hold the required capability")
            token = grant.to_json()
            self._in_flight_dispatches += 1
        try:
            return self._broker.dispatch(
                token=token,
                actor_id=self._actor_id,
                task_id=self._task_id,
                action_id=action_id,
                arguments=arguments,
                now=now,
                session_id=self._session_id,
            )
        finally:
            with self._lock:
                self._in_flight_dispatches -= 1

    def close(self) -> None:
        with self._lock:
            if self._state is ExecutionSessionState.CLOSED:
                return
            self._state = ExecutionSessionState.CLOSING
            for grant in self._grants.values():
                self._authority.revoke(grant.grant_id)
            self._audit("SESSION_CLOSED")
            self._state = ExecutionSessionState.CLOSED

    def _audit(self, outcome: str) -> None:
        self._audit_sink.append(AuditRecord(
            event_id=new_event_id(),
            task_id=self._task_id,
            actor_id=self._actor_id,
            event_type="EXECUTION_SESSION",
            policy_version=self._policy_version,
            decision_id=self._decision_id,
            outcome=outcome,
            details={"session_id": self._session_id},
        ))

    def __enter__(self) -> Self:
        self.activate()
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self.close()


class ExecutionSessionManager:
    """Creates sessions only from an ALLOW decision and explicit capability scopes."""

    def __init__(
        self,
        *,
        authority: CapabilityAuthority,
        broker: CapabilityBroker,
        audit_sink: AuditSink,
        grant_ttl_seconds: int = 30,
    ) -> None:
        if not isinstance(authority, CapabilityAuthority):
            raise TypeError("a host CapabilityAuthority is required")
        if not isinstance(broker, CapabilityBroker):
            raise TypeError("a host CapabilityBroker is required")
        if not broker.is_bound_to(authority, audit_sink):
            raise ValueError("session manager and broker must share authority and audit sink")
        if not isinstance(grant_ttl_seconds, int) or isinstance(grant_ttl_seconds, bool) or grant_ttl_seconds <= 0:
            raise ValueError("grant_ttl_seconds must be a positive integer")
        self._authority = authority
        self._broker = broker
        self._audit_sink = audit_sink
        self._grant_ttl_seconds = grant_ttl_seconds

    def is_bound_to(self, audit_sink: AuditSink) -> bool:
        """Check that engine lifecycle events and session events share one audit sink."""
        return self._audit_sink is audit_sink

    def open(
        self,
        request: ExecutionRequest,
        decision: PolicyDecision,
        scope_by_capability: dict[str, str],
        *,
        now: int | None = None,
    ) -> ExecutionSession:
        grants = self._authority.issue(
            request,
            decision,
            scope_by_capability,
            ttl_seconds=self._grant_ttl_seconds,
            now=now,
        )
        session = ExecutionSession(
            session_id=str(uuid4()),
            actor_id=request.actor_id,
            task_id=request.task_id,
            decision_id=decision.decision_id,
            grants=grants,
            authority=self._authority,
            broker=self._broker,
            audit_sink=self._audit_sink,
            policy_version=decision.policy_version,
        )
        try:
            session._audit("SESSION_OPENED")
        except Exception:
            for grant in grants:
                self._authority.revoke(grant.grant_id)
            raise
        return session
