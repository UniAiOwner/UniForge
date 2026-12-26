"""P3.2–P3.3 Engine Capability Registry & Request Compatibility Validator."""

from __future__ import annotations

from unimemory.graph_intelligence.contracts import GraphProjection
from unimemory.graph_intelligence.engines.contracts import (
    EngineCapability,
    EngineTaskKind,
    IntelligenceRequest,
)


class CompatibilityError(ValueError):
    """Raised when an intelligence request is incompatible with an engine or snapshot."""


class EngineCapabilityRegistry:
    """In-memory registry of declared Graph Intelligence engine capabilities."""

    def __init__(self) -> None:
        self._capabilities: dict[str, EngineCapability] = {}

    def register(self, capability: EngineCapability) -> None:
        self._capabilities[capability.engine_id] = capability

    def get(self, engine_id: str) -> EngineCapability:
        if engine_id not in self._capabilities:
            raise KeyError(f"Engine '{engine_id}' is not registered.")
        return self._capabilities[engine_id]

    def list_capabilities(self) -> tuple[EngineCapability, ...]:
        return tuple(self._capabilities[k] for k in sorted(self._capabilities))

    def find_for_task(self, task: EngineTaskKind) -> tuple[EngineCapability, ...]:
        return tuple(
            cap for cap in self.list_capabilities() if task in cap.supported_tasks
        )


def validate_request_compatibility(
    request: IntelligenceRequest,
    capability: EngineCapability,
    projection: GraphProjection | None = None,
) -> None:
    """Fail-closed validation of task, scope, snapshot reference, and graph size bounds."""
    if not request.snapshot_id.strip() or not request.source_revision.strip():
        raise CompatibilityError("Request must carry non-empty snapshot_id and source_revision.")

    if request.task not in capability.supported_tasks:
        raise CompatibilityError(
            f"Engine '{capability.engine_id}' does not support task '{request.task.value}'."
        )

    if request.scope.kind not in capability.supported_scopes:
        raise CompatibilityError(
            f"Engine '{capability.engine_id}' does not support scope '{request.scope.kind.value}'."
        )

    if projection is not None:
        manifest = projection.manifest
        if request.snapshot_id != manifest.snapshot_id:
            raise CompatibilityError(
                f"Snapshot mismatch: request={request.snapshot_id}, projection={manifest.snapshot_id}."
            )
        if request.source_revision != manifest.source_revision:
            raise CompatibilityError(
                f"Source revision mismatch: request={request.source_revision}, projection={manifest.source_revision}."
            )
        if request.scope != manifest.scope:
            raise CompatibilityError("Request scope does not match projection scope.")
        if manifest.node_count > capability.max_nodes:
            raise CompatibilityError(
                f"Projection node_count={manifest.node_count} exceeds engine max_nodes={capability.max_nodes}."
            )
        if manifest.edge_count > capability.max_edges:
            raise CompatibilityError(
                f"Projection edge_count={manifest.edge_count} exceeds engine max_edges={capability.max_edges}."
            )
