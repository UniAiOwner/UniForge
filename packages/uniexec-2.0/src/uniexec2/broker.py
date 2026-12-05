"""Host-side capability verification and narrow action dispatch.

This broker is trusted host code. Tokens and signing keys must never be passed
into an untrusted execution workload. Only explicitly registered host actions
can be dispatched, and authorization is checked immediately before each call.
"""
from __future__ import annotations

import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from math import isfinite
from types import MappingProxyType
from typing import Any

from uniexec2.audit import AuditSink, new_event_id
from uniexec2.capabilities import CapabilityAuthority, CapabilityError
from uniexec2.models import AuditRecord


Arguments = Mapping[str, Any]
ScopeResolver = Callable[[Arguments], str]
ActionHandler = Callable[[Arguments], Any]

_ACTION_ID = re.compile(r"^[a-z][a-z0-9]*(?:[._-][a-z0-9]+)*$")


def _freeze(value: Any, depth: int = 0) -> Any:
    """Copy JSON-like action data into recursively immutable host values."""
    if depth > 16:
        raise CapabilityError("host action arguments exceed maximum nesting")
    if value is None or type(value) in (str, bool, int):
        return value
    if type(value) is float:
        if not isfinite(value):
            raise CapabilityError("host action arguments must contain finite numbers")
        return value
    if isinstance(value, Mapping):
        if any(not isinstance(key, str) for key in value):
            raise CapabilityError("host action argument objects require string keys")
        return MappingProxyType({key: _freeze(item, depth + 1) for key, item in value.items()})
    if isinstance(value, (list, tuple)):
        return tuple(_freeze(item, depth + 1) for item in value)
    raise CapabilityError("host action arguments must contain JSON-like values")


@dataclass(frozen=True, slots=True)
class HostAction:
    """A trusted, statically registered host operation."""

    action_id: str
    capability: str
    resolve_scope: ScopeResolver
    handler: ActionHandler


class CapabilityBroker:
    """Verifies a grant for every dispatch and invokes only registered actions.

    The caller is responsible for authenticating actor_id/task_id from trusted
    host-side context. Never accept these identities or grant tokens directly
    from an untrusted workload.
    """

    def __init__(
        self,
        authority: CapabilityAuthority,
        actions: tuple[HostAction, ...] | list[HostAction],
        *,
        audit_sink: AuditSink | None = None,
        policy_version: str = "capability-broker",
    ) -> None:
        if not isinstance(authority, CapabilityAuthority):
            raise TypeError("a host CapabilityAuthority is required")
        if not isinstance(policy_version, str) or not policy_version.strip():
            raise ValueError("policy_version must be non-empty")
        registry: dict[str, HostAction] = {}
        for action in actions:
            if not isinstance(action, HostAction):
                raise TypeError("actions must contain HostAction values")
            if not isinstance(action.action_id, str) or not _ACTION_ID.fullmatch(action.action_id):
                raise ValueError("action_id must be a normalized lowercase identifier")
            if not isinstance(action.capability, str) or not action.capability.strip():
                raise ValueError("action capability must be non-empty")
            if not callable(action.resolve_scope) or not callable(action.handler):
                raise TypeError("action scope resolver and handler must be callable")
            if action.action_id in registry:
                raise ValueError(f"duplicate host action: {action.action_id}")
            registry[action.action_id] = action
        self._authority = authority
        self._actions = MappingProxyType(registry)
        self._audit_sink = audit_sink
        self._policy_version = policy_version

    def is_bound_to(self, authority: CapabilityAuthority, audit_sink: AuditSink) -> bool:
        """Check that a session manager shares this broker's trust and audit roots."""
        return self._authority is authority and self._audit_sink is audit_sink

    def required_capability(self, action_id: str) -> str:
        """Return the registered capability for an action, without dispatching it."""
        action = self._actions.get(action_id) if isinstance(action_id, str) else None
        if action is None:
            raise CapabilityError("host action is not registered")
        return action.capability

    def dispatch(
        self,
        *,
        token: str,
        actor_id: str,
        task_id: str,
        action_id: str,
        arguments: Mapping[str, Any],
        now: int | None = None,
        session_id: str | None = None,
    ) -> Any:
        """Authorize and invoke one registered host action.

        Arguments are copied before scope resolution and handler invocation.
        Scope resolvers and handlers are trusted host code; they must validate
        their own argument schemas and must not exceed the resolved scope.
        """
        if not isinstance(actor_id, str) or not actor_id.strip():
            raise CapabilityError("trusted actor identity is required")
        if not isinstance(task_id, str) or not task_id.strip():
            raise CapabilityError("trusted task identity is required")
        if session_id is not None and (not isinstance(session_id, str) or not session_id.strip()):
            raise CapabilityError("session_id must be non-empty text when supplied")
        if not isinstance(action_id, str) or action_id not in self._actions:
            self._audit(task_id, actor_id, action_id if isinstance(action_id, str) else "invalid", "DENIED", "UNKNOWN_ACTION", session_id)
            raise CapabilityError("host action is not registered")
        if not isinstance(arguments, Mapping) or any(not isinstance(key, str) for key in arguments):
            self._audit(task_id, actor_id, action_id, "DENIED", "INVALID_ARGUMENTS", session_id)
            raise CapabilityError("host action arguments must be a string-keyed mapping")

        action = self._actions[action_id]
        safe_arguments = _freeze(dict(arguments))
        try:
            scope = action.resolve_scope(safe_arguments)
            if not isinstance(scope, str) or not scope.strip() or len(scope) > 1024:
                raise CapabilityError("host action resolved an invalid scope")
            grant = self._authority.verify(
                token,
                actor_id=actor_id,
                task_id=task_id,
                capability=action.capability,
                scope=scope,
                now=now,
            )
        except CapabilityError as exc:
            self._audit(task_id, actor_id, action_id, "DENIED", type(exc).__name__, session_id)
            raise
        except Exception as exc:
            self._audit(task_id, actor_id, action_id, "DENIED", "SCOPE_RESOLUTION_FAILED", session_id)
            raise CapabilityError("host action scope resolution failed") from exc

        # Audit authorization before crossing the host-action boundary. If the
        # sink fails, dispatch stops rather than executing unaudited work.
        self._audit(task_id, actor_id, action_id, "AUTHORIZED", grant.decision_id, session_id)
        try:
            result = action.handler(safe_arguments)
        except Exception:
            self._audit(task_id, actor_id, action_id, "HANDLER_ERROR", grant.decision_id, session_id)
            raise
        self._audit(task_id, actor_id, action_id, "COMPLETED", grant.decision_id, session_id)
        return result

    def _audit(
        self,
        task_id: str,
        actor_id: str,
        action_id: str,
        outcome: str,
        detail: str,
        session_id: str | None = None,
    ) -> None:
        if self._audit_sink is None:
            return
        details = {"action_id": action_id, "detail": detail}
        if session_id is not None:
            details["session_id"] = session_id
        self._audit_sink.append(AuditRecord(
            event_id=new_event_id(),
            task_id=task_id,
            actor_id=actor_id,
            event_type="HOST_ACTION",
            policy_version=self._policy_version,
            decision_id=detail if outcome in {"AUTHORIZED", "COMPLETED", "HANDLER_ERROR"} else None,
            outcome=outcome,
            details=details,
        ))
