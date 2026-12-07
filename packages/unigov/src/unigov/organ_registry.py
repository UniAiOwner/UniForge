"""Thread-safe Organ Lifecycle & Discovery Registry for UniGov 2.1 U2.

Manages organ registration, dependency DAG validation (missing dependencies and
cycle rejection), lifecycle state transitions, and health discovery.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass, field
from typing import Any, Protocol, runtime_checkable

from unigov.organ_contracts import (
    OrganInvocationEnvelope,
    OrganLifecycleState,
    OrganRegistrationSpec,
    OrganResponseEnvelope,
)


class OrganRegistryError(RuntimeError):
    """Base error for organ registry validation and lifecycle failures."""


class OrganUnavailableError(OrganRegistryError):
    """Raised when an organ is requested while UNAVAILABLE, FAILED, or SHUTTING_DOWN."""


@runtime_checkable
class OrganAdapterProtocol(Protocol):
    """Protocol that every cognitive organ adapter must satisfy."""

    @property
    def spec(self) -> OrganRegistrationSpec: ...

    def initialize(self) -> None: ...

    def shutdown(self) -> None: ...

    def health_check(self) -> dict[str, Any]: ...

    def invoke(self, envelope: OrganInvocationEnvelope) -> OrganResponseEnvelope: ...


@dataclass
class _RegisteredOrganEntry:
    adapter: OrganAdapterProtocol
    spec: OrganRegistrationSpec
    state: OrganLifecycleState = OrganLifecycleState.REGISTERED
    last_error: str | None = None
    failure_count: int = 0
    registered_by: str = "unigov-system"
    metadata: dict[str, Any] = field(default_factory=dict)


class OrganRegistry:
    """Thread-safe registry for the five canonical UniGov cognitive organs."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._organs: dict[str, _RegisteredOrganEntry] = {}
        self._capability_index: dict[str, str] = {}  # capability_id -> organ_id

    def register_organ(
        self,
        adapter: OrganAdapterProtocol,
        *,
        actor: str = "unigov-system",
        authorized: bool = True,
    ) -> OrganRegistrationSpec:
        """Register an organ adapter after validating authorization and uniqueness."""
        if not authorized or not isinstance(actor, str) or not actor.strip():
            raise OrganRegistryError("Unauthorized organ registration attempt rejected")
        if not isinstance(adapter, OrganAdapterProtocol):
            raise OrganRegistryError("Adapter must implement OrganAdapterProtocol")

        spec = adapter.spec
        if not isinstance(spec, OrganRegistrationSpec):
            raise OrganRegistryError("adapter.spec must be an OrganRegistrationSpec")

        with self._lock:
            if spec.organ_id in self._organs:
                raise OrganRegistryError(f"Duplicate organ_id '{spec.organ_id}' is already registered")
            for cap in spec.capabilities:
                owner = self._capability_index.get(cap.capability_id)
                if owner is not None:
                    raise OrganRegistryError(
                        f"Duplicate capability_id '{cap.capability_id}' already owned by '{owner}'"
                    )

            self._organs[spec.organ_id] = _RegisteredOrganEntry(
                adapter=adapter,
                spec=spec,
                state=OrganLifecycleState.REGISTERED,
                registered_by=actor.strip(),
            )
            for cap in spec.capabilities:
                self._capability_index[cap.capability_id] = spec.organ_id
            return spec

    def _validate_dependencies_locked(self, organ_id: str, visiting: set[str] | None = None) -> None:
        """Detect missing dependencies and dependency cycles under lock."""
        if organ_id not in self._organs:
            raise OrganRegistryError(f"Organ '{organ_id}' is not registered")
        visiting = set(visiting or set())
        if organ_id in visiting:
            raise OrganRegistryError(f"Dependency cycle detected involving '{organ_id}'")
        visiting.add(organ_id)

        spec = self._organs[organ_id].spec
        for dep_id in spec.dependencies:
            if dep_id == organ_id:
                raise OrganRegistryError(f"Self-dependency cycle detected on '{organ_id}'")
            if dep_id not in self._organs:
                raise OrganRegistryError(
                    f"Organ '{organ_id}' depends on missing organ '{dep_id}'"
                )
            self._validate_dependencies_locked(dep_id, visiting)

    def initialize_organ(self, organ_id: str) -> OrganLifecycleState:
        """Initialize a registered organ and its dependencies in topological order."""
        with self._lock:
            self._validate_dependencies_locked(organ_id)
            entry = self._organs[organ_id]
            if entry.state == OrganLifecycleState.READY:
                return OrganLifecycleState.READY
            if entry.state == OrganLifecycleState.SHUTTING_DOWN:
                raise OrganRegistryError(f"Cannot initialize '{organ_id}' while SHUTTING_DOWN")
            deps = list(entry.spec.dependencies)

        for dep_id in deps:
            dep_state = self.initialize_organ(dep_id)
            if dep_state not in {OrganLifecycleState.READY, OrganLifecycleState.DEGRADED}:
                raise OrganRegistryError(
                    f"Dependency '{dep_id}' for '{organ_id}' failed to reach READY (state={dep_state.value})"
                )

        with self._lock:
            entry = self._organs[organ_id]
            entry.state = OrganLifecycleState.INITIALIZING
            entry.last_error = None

        try:
            entry.adapter.initialize()
        except Exception as exc:  # noqa: BLE001 — lifecycle boundary; marks organ FAILED & records last_error
            with self._lock:
                entry.state = OrganLifecycleState.FAILED
                entry.last_error = f"{type(exc).__name__}: {exc}"
                entry.failure_count += 1
            return OrganLifecycleState.FAILED

        with self._lock:
            entry.state = OrganLifecycleState.READY
            return entry.state

    def initialize_all(self) -> dict[str, OrganLifecycleState]:
        """Validate full dependency DAG and initialize all registered organs."""
        with self._lock:
            organ_ids = list(self._organs.keys())
            for oid in organ_ids:
                self._validate_dependencies_locked(oid)

        results: dict[str, OrganLifecycleState] = {}
        for oid in organ_ids:
            results[oid] = self.initialize_organ(oid)
        return results

    def shutdown_organ(self, organ_id: str) -> OrganLifecycleState:
        """Gracefully shut down a registered organ."""
        with self._lock:
            if organ_id not in self._organs:
                raise OrganRegistryError(f"Organ '{organ_id}' is not registered")
            entry = self._organs[organ_id]
            entry.state = OrganLifecycleState.SHUTTING_DOWN

        try:
            entry.adapter.shutdown()
        except Exception as exc:  # noqa: BLE001 — shutdown boundary; marks organ FAILED & records last_error
            with self._lock:
                entry.state = OrganLifecycleState.FAILED
                entry.last_error = f"{type(exc).__name__}: {exc}"
                entry.failure_count += 1
            return OrganLifecycleState.FAILED

        with self._lock:
            entry.state = OrganLifecycleState.UNAVAILABLE
            return entry.state

    def shutdown_all(self) -> dict[str, OrganLifecycleState]:
        """Shut down all registered organs in reverse registration order."""
        with self._lock:
            organ_ids = list(reversed(list(self._organs.keys())))
        return {oid: self.shutdown_organ(oid) for oid in organ_ids}

    def set_organ_state(
        self,
        organ_id: str,
        new_state: OrganLifecycleState,
        *,
        reason: str | None = None,
    ) -> OrganLifecycleState:
        """Explicitly update an organ's lifecycle state (e.g. DEGRADED or UNAVAILABLE)."""
        with self._lock:
            if organ_id not in self._organs:
                raise OrganRegistryError(f"Organ '{organ_id}' is not registered")
            entry = self._organs[organ_id]
            entry.state = new_state
            if reason is not None:
                entry.last_error = reason
            if new_state == OrganLifecycleState.FAILED:
                entry.failure_count += 1
            return entry.state

    def get_state(self, organ_id: str) -> OrganLifecycleState:
        with self._lock:
            if organ_id not in self._organs:
                raise OrganRegistryError(f"Organ '{organ_id}' is not registered")
            return self._organs[organ_id].state

    def get_adapter(self, organ_id: str, *, require_ready: bool = True) -> OrganAdapterProtocol:
        """Retrieve an organ adapter, enforcing lifecycle availability."""
        with self._lock:
            if organ_id not in self._organs:
                raise OrganRegistryError(f"Organ '{organ_id}' is not registered")
            entry = self._organs[organ_id]
            if require_ready and entry.state not in {
                OrganLifecycleState.READY,
                OrganLifecycleState.DEGRADED,
            }:
                raise OrganUnavailableError(
                    f"Organ '{organ_id}' is not callable in state {entry.state.value}"
                )
            return entry.adapter

    def resolve_capability(self, capability_id: str) -> str:
        """Return the organ_id owning a capability_id."""
        with self._lock:
            if capability_id not in self._capability_index:
                raise OrganRegistryError(f"Capability '{capability_id}' is not registered")
            return self._capability_index[capability_id]

    def discover(
        self,
        capability_id: str | None = None,
        *,
        include_unavailable: bool = False,
    ) -> list[dict[str, Any]]:
        """Discover registered organs, optionally filtered by capability and readiness."""
        with self._lock:
            items: list[dict[str, Any]] = []
            for entry in self._organs.values():
                if not include_unavailable and entry.state not in {
                    OrganLifecycleState.READY,
                    OrganLifecycleState.DEGRADED,
                }:
                    continue
                cap_ids = [c.capability_id for c in entry.spec.capabilities]
                if capability_id is not None and capability_id not in cap_ids:
                    continue
                items.append(
                    {
                        "organ_id": entry.spec.organ_id,
                        "display_name": entry.spec.display_name,
                        "version": entry.spec.version,
                        "state": entry.state.value,
                        "capabilities": cap_ids,
                        "dependencies": list(entry.spec.dependencies),
                        "authority_scope": entry.spec.authority_scope,
                        "failure_count": entry.failure_count,
                        "last_error": entry.last_error,
                    }
                )
            return items

    def health_snapshot(self) -> dict[str, Any]:
        """Return full health and lifecycle snapshot across all registered organs."""
        with self._lock:
            organs_snapshot: dict[str, Any] = {}
            for oid, entry in self._organs.items():
                adapter_health = {}
                try:
                    adapter_health = entry.adapter.health_check()
                except Exception as exc:  # noqa: BLE001 — health-check boundary; surfaces error in snapshot
                    adapter_health = {"error": f"{type(exc).__name__}: {exc}"}
                organs_snapshot[oid] = {
                    "state": entry.state.value,
                    "version": entry.spec.version,
                    "failure_count": entry.failure_count,
                    "last_error": entry.last_error,
                    "capabilities": [c.capability_id for c in entry.spec.capabilities],
                    "adapter_health": adapter_health,
                }
            return {
                "total_organs": len(self._organs),
                "ready_organs": sum(
                    1
                    for e in self._organs.values()
                    if e.state in {OrganLifecycleState.READY, OrganLifecycleState.DEGRADED}
                ),
                "organs": organs_snapshot,
            }
