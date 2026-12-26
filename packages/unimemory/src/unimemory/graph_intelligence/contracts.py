"""Versioned, read-only contracts for Uni-GIF graph projections.

These models describe disposable graph views. They do not own or mutate facts;
SQLite/UM-PIE/UPIS remain authoritative.
"""
from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator


GRAPH_SCHEMA_VERSION = "1.0.0"


class ScopeKind(StrEnum):
    GLOBAL = "GLOBAL"
    PROJECT = "PROJECT"
    APPROVED_AGGREGATE = "APPROVED_AGGREGATE"


class SnapshotStatus(StrEnum):
    COMPLETE = "COMPLETE"
    INCOMPLETE = "INCOMPLETE"


class ContractModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class ProjectionScope(ContractModel):
    """One projection has exactly one explicit, enforceable data boundary."""

    kind: ScopeKind
    project_id: str | None = None
    aggregate_id: str | None = None
    approval_reference: str | None = None

    @model_validator(mode="after")
    def validate_scope_shape(self) -> "ProjectionScope":
        if self.kind == ScopeKind.GLOBAL:
            if any((self.project_id, self.aggregate_id, self.approval_reference)):
                raise ValueError("GLOBAL scope cannot carry project or aggregate selectors")
        elif self.kind == ScopeKind.PROJECT:
            if not self.project_id or self.aggregate_id or self.approval_reference:
                raise ValueError("PROJECT scope requires only project_id")
            if not _valid_project_id(self.project_id):
                raise ValueError("invalid project_id")
        else:
            if self.project_id or not self.aggregate_id:
                raise ValueError("APPROVED_AGGREGATE requires aggregate_id and no raw project selector")
            if not self.approval_reference or not self.approval_reference.strip():
                raise ValueError("APPROVED_AGGREGATE requires an approval_reference")
        return self


def _valid_project_id(value: str) -> bool:
    import re
    return bool(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}", value)) and ".." not in value


class TemporalSelector(ContractModel):
    """Point-in-time filters; no selector means current-state projection."""

    valid_at: str | None = None
    tx_at: str | None = None

    @property
    def is_current_view(self) -> bool:
        return self.valid_at is None and self.tx_at is None


class EvidenceReference(ContractModel):
    source_kind: str = Field(min_length=1)
    source_id: str = Field(min_length=1)
    source_revision: str = ""
    provenance: str = Field(min_length=1)
    authority: str = Field(min_length=1)
    locator: str = ""


class GraphNode(ContractModel):
    node_id: str
    scope: ProjectionScope
    node_type: str = "ENTITY"
    canonical_key: str = Field(min_length=1)
    display_name: str = Field(min_length=1)
    description: str = ""
    attributes: dict[str, Any] = Field(default_factory=dict)
    evidence: tuple[EvidenceReference, ...] = ()


class GraphEdge(ContractModel):
    edge_id: str
    scope: ProjectionScope
    source_node_id: str
    target_node_id: str
    predicate: str = Field(min_length=1)
    directed: bool = True
    symmetric: bool = False
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    fact_id: str = Field(min_length=1)
    valid_from: str
    valid_to: str | None = None
    tx_from: str | None = None
    tx_to: str | None = None
    provenance: str = Field(min_length=1)
    authority: str = Field(min_length=1)
    lifecycle_status: str = "active"
    attributes: dict[str, Any] = Field(default_factory=dict)
    evidence: tuple[EvidenceReference, ...] = ()


class GraphProjectionSpec(ContractModel):
    scope: ProjectionScope
    temporal: TemporalSelector = Field(default_factory=TemporalSelector)
    schema_version: str = GRAPH_SCHEMA_VERSION
    include_inactive: bool = False
    max_nodes: int = Field(default=100_000, ge=1)
    max_edges: int = Field(default=500_000, ge=1)


class GraphSnapshotManifest(ContractModel):
    snapshot_id: str = Field(min_length=1)
    schema_version: str = GRAPH_SCHEMA_VERSION
    source_revision: str = Field(min_length=1)
    scope: ProjectionScope
    temporal: TemporalSelector
    created_at: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())
    node_count: int = Field(ge=0)
    edge_count: int = Field(ge=0)
    content_digest: str = Field(pattern=r"^[a-f0-9]{64}$")
    status: SnapshotStatus = SnapshotStatus.COMPLETE
    warnings: tuple[str, ...] = ()


class GraphProjection(ContractModel):
    manifest: GraphSnapshotManifest
    nodes: tuple[GraphNode, ...] = ()
    edges: tuple[GraphEdge, ...] = ()

    @model_validator(mode="after")
    def validate_projection_integrity(self) -> "GraphProjection":
        if self.manifest.node_count != len(self.nodes):
            raise ValueError("manifest node_count does not match projection")
        if self.manifest.edge_count != len(self.edges):
            raise ValueError("manifest edge_count does not match projection")
        node_ids = [node.node_id for node in self.nodes]
        edge_ids = [edge.edge_id for edge in self.edges]
        if len(node_ids) != len(set(node_ids)):
            raise ValueError("duplicate node_id")
        if len(edge_ids) != len(set(edge_ids)):
            raise ValueError("duplicate edge_id")
        if any(node.scope != self.manifest.scope for node in self.nodes):
            raise ValueError("node scope differs from snapshot scope")
        if any(edge.scope != self.manifest.scope for edge in self.edges):
            raise ValueError("edge scope differs from snapshot scope")
        known_nodes = set(node_ids)
        if any(edge.source_node_id not in known_nodes or edge.target_node_id not in known_nodes for edge in self.edges):
            raise ValueError("edge references a node outside the projection")
        expected_digest = projection_content_digest(self.nodes, self.edges)
        if self.manifest.content_digest != expected_digest:
            raise ValueError("manifest content_digest does not match projection content")
        return self


def stable_node_id(scope: ProjectionScope, node_type: str, canonical_key: str) -> str:
    """Stable scoped identity; display labels never participate in identity."""
    payload = {
        "scope": scope.model_dump(mode="json"),
        "node_type": node_type.strip().upper(),
        "canonical_key": canonical_key.strip().casefold(),
    }
    digest = hashlib.sha256(_canonical_json(payload).encode("utf-8")).hexdigest()
    return f"node_{digest[:24]}"


def stable_edge_id(scope: ProjectionScope, fact_id: str) -> str:
    """Stable edge identity anchored to the authoritative source fact."""
    payload = {"scope": scope.model_dump(mode="json"), "fact_id": fact_id}
    digest = hashlib.sha256(_canonical_json(payload).encode("utf-8")).hexdigest()
    return f"edge_{digest[:24]}"


def projection_content_digest(nodes: tuple[GraphNode, ...], edges: tuple[GraphEdge, ...]) -> str:
    """Canonical digest independent of input ordering."""
    payload = {
        "nodes": [n.model_dump(mode="json") for n in sorted(nodes, key=lambda item: item.node_id)],
        "edges": [e.model_dump(mode="json") for e in sorted(edges, key=lambda item: item.edge_id)],
    }
    return hashlib.sha256(_canonical_json(payload).encode("utf-8")).hexdigest()


def _canonical_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str)



def stable_snapshot_id(
    scope: ProjectionScope,
    temporal: TemporalSelector,
    source_revision: str,
    content_digest: str,
    schema_version: str = GRAPH_SCHEMA_VERSION,
) -> str:
    """Content-addressed snapshot identity bound to scope, time and schema."""
    payload = {
        "scope": scope.model_dump(mode="json"),
        "temporal": temporal.model_dump(mode="json"),
        "source_revision": source_revision,
        "content_digest": content_digest,
        "schema_version": schema_version,
    }
    digest = hashlib.sha256(_canonical_json(payload).encode("utf-8")).hexdigest()
    return f"gif_{digest[:24]}"
