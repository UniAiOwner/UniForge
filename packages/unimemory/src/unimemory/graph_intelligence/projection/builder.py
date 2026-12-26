"""Deterministic read-only graph projection from authoritative semantic facts."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from pathlib import Path
from typing import Any

from unimemory.graph_intelligence.contracts import (
    GRAPH_SCHEMA_VERSION,
    EvidenceReference,
    GraphEdge,
    GraphNode,
    GraphProjection,
    GraphSnapshotManifest,
    ProjectionScope,
    ScopeKind,
    SnapshotStatus,
    TemporalSelector,
    projection_content_digest,
    stable_edge_id,
    stable_node_id,
    stable_snapshot_id,
)


class GraphProjectionBuilder:
    """Build bounded, disposable projections without mutating source databases.

    Project builds resolve their source path through a read-only ProjectRegistry.
    Cross-project raw graph unions are deliberately unsupported; aggregate scope
    must be sourced from the sanitized, threshold-approved GlobalIntelligence
    layer by a separate adapter.
    """

    @classmethod
    def build_global(
        cls,
        db_path: Path | str,
        *,
        temporal: TemporalSelector | None = None,
        include_inactive: bool = False,
        max_nodes: int = 100_000,
        max_edges: int = 500_000,
    ) -> GraphProjection:
        scope = ProjectionScope(kind=ScopeKind.GLOBAL)
        return cls._build_path(
            Path(db_path),
            scope=scope,
            temporal=temporal or TemporalSelector(),
            include_inactive=include_inactive,
            max_nodes=max_nodes,
            max_edges=max_edges,
        )

    @classmethod
    def build_project(
        cls,
        registry: Any,
        project_id: str,
        *,
        temporal: TemporalSelector | None = None,
        include_inactive: bool = False,
        max_nodes: int = 100_000,
        max_edges: int = 500_000,
    ) -> GraphProjection:
        if not getattr(registry, "read_only", False):
            raise ValueError("project projection requires a read-only ProjectRegistry")
        record = registry.get_project(project_id)
        if not record:
            raise KeyError(f"project '{project_id}' is not registered")
        scope = ProjectionScope(kind=ScopeKind.PROJECT, project_id=project_id)
        return cls._build_path(
            Path(record["intelligence_db_path"]),
            scope=scope,
            temporal=temporal or TemporalSelector(),
            include_inactive=include_inactive,
            max_nodes=max_nodes,
            max_edges=max_edges,
        )

    @classmethod
    def build_approved_aggregate(
        cls,
        global_layer: Any,
        registry: Any,
        *,
        aggregate_id: str,
        approval_reference: str,
        governance_db_path: Path | str,
        max_nodes: int = 10_000,
    ) -> GraphProjection:
        """Build only from sanitized GlobalIntelligence aggregates with live consent and UPIS approval."""
        from unimemory.graph_intelligence.projection.aggregate import ApprovedAggregateProjectionBuilder

        return ApprovedAggregateProjectionBuilder.build(
            global_layer,
            registry,
            aggregate_id=aggregate_id,
            approval_reference=approval_reference,
            governance_db_path=governance_db_path,
            max_nodes=max_nodes,
        )

    @classmethod
    def _build_path(
        cls,
        db_path: Path,
        *,
        scope: ProjectionScope,
        temporal: TemporalSelector,
        include_inactive: bool,
        max_nodes: int,
        max_edges: int,
    ) -> GraphProjection:
        if max_nodes < 1 or max_edges < 1:
            raise ValueError("max_nodes and max_edges must be positive")
        resolved = db_path.expanduser().resolve()
        if not resolved.is_file():
            raise FileNotFoundError(f"projection source database does not exist: {resolved}")

        uri = f"{resolved.as_uri()}?mode=ro"
        conn = sqlite3.connect(uri, uri=True, timeout=10.0)
        conn.row_factory = sqlite3.Row
        try:
            conn.execute("PRAGMA query_only = ON")
            has_table = conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'semantic_triplets'"
            ).fetchone()
            if not has_table:
                raise ValueError("source database has no semantic_triplets table")

            clauses: list[str] = []
            params: list[str] = []
            if temporal.valid_at is not None:
                clauses.append("valid_from <= ? AND (valid_to IS NULL OR valid_to > ?)")
                params.extend([temporal.valid_at, temporal.valid_at])
            if temporal.tx_at is not None:
                clauses.append("COALESCE(tx_from, valid_from) <= ? AND (tx_to IS NULL OR tx_to > ?)")
                params.extend([temporal.tx_at, temporal.tx_at])
            if temporal.is_current_view and not include_inactive:
                clauses.append("is_current = 1")
            where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""

            sql = f"""
                SELECT fact_id, subject, predicate, object, confidence,
                       valid_from, valid_to, is_current, tx_from, tx_to,
                       provenance, authority
                FROM semantic_triplets
                {where_sql}
                ORDER BY fact_id ASC
            """
            cursor = conn.execute(sql, params)
            source_hasher = hashlib.sha256()
            selected_rows: list[dict[str, Any]] = []
            source_row_count = 0
            for row in cursor:
                item = dict(row)
                source_hasher.update(
                    json.dumps(item, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str).encode(
                        "utf-8"
                    )
                )
                source_hasher.update(b"\n")
                source_row_count += 1
                if len(selected_rows) < max_edges:
                    selected_rows.append(item)
            source_revision = source_hasher.hexdigest()
        finally:
            conn.close()

        warnings: list[str] = []
        if source_row_count > max_edges:
            warnings.append(f"MAX_EDGES_REACHED:{max_edges}")

        node_records: dict[str, dict[str, Any]] = {}
        edge_records: list[GraphEdge] = []
        for row in selected_rows:
            fact_id = str(row["fact_id"])
            provenance = str(row.get("provenance") or "unspecified")
            authority = str(row.get("authority") or "unspecified")
            is_current = int(row.get("is_current", 1))
            tx_to_val = str(row["tx_to"]) if row.get("tx_to") is not None else None
            tx_from_val = str(row["tx_from"]) if row.get("tx_from") is not None else None
            source_version = tx_from_val or str(row["valid_from"])
            auth_low = authority.strip().lower()
            prov_low = provenance.strip().lower()
            if "revoked" in auth_low or "revoked" in prov_low:
                lifecycle_status = "revoked"
            elif is_current == 0 or tx_to_val is not None:
                lifecycle_status = "superseded"
            else:
                lifecycle_status = "active"
            evidence = EvidenceReference(
                source_kind="SEMANTIC_FACT",
                source_id=fact_id,
                source_revision=source_revision,
                provenance=provenance,
                authority=authority,
                locator=f"version:{source_version};status:{lifecycle_status}",
            )
            entity_values = (str(row["subject"]), str(row["object"]))
            node_ids = [stable_node_id(scope, "ENTITY", value) for value in entity_values]
            new_ids = {node_id for node_id in node_ids if node_id not in node_records}
            if len(node_records) + len(new_ids) > max_nodes:
                if "MAX_NODES_REACHED" not in warnings:
                    warnings.append(f"MAX_NODES_REACHED:{max_nodes}")
                continue

            for value, node_id in zip(entity_values, node_ids, strict=True):
                record = node_records.setdefault(
                    node_id,
                    {
                        "node_id": node_id,
                        "scope": scope,
                        "node_type": "ENTITY",
                        "canonical_key": value.strip().casefold(),
                        "display_name": value.strip(),
                        "description": "",
                        "attributes": {"source_revision": source_revision, "lifecycle_statuses": []},
                        "evidence": {},
                    },
                )
                record["evidence"][fact_id] = evidence
                statuses = record["attributes"]["lifecycle_statuses"]
                if lifecycle_status not in statuses:
                    statuses.append(lifecycle_status)
                    statuses.sort()

            edge_records.append(
                GraphEdge(
                    edge_id=stable_edge_id(scope, fact_id),
                    scope=scope,
                    source_node_id=node_ids[0],
                    target_node_id=node_ids[1],
                    predicate=str(row["predicate"]),
                    directed=True,
                    symmetric=False,
                    confidence=float(row["confidence"]),
                    fact_id=fact_id,
                    valid_from=str(row["valid_from"]),
                    valid_to=str(row["valid_to"]) if row["valid_to"] is not None else None,
                    tx_from=tx_from_val,
                    tx_to=tx_to_val,
                    provenance=provenance,
                    authority=authority,
                    lifecycle_status=lifecycle_status,
                    attributes={
                        "source_version": source_version,
                        "lifecycle_status": lifecycle_status,
                        "is_current": bool(is_current),
                    },
                    evidence=(evidence,),
                )
            )

        nodes = tuple(
            GraphNode(
                **{
                    **record,
                    "evidence": tuple(record["evidence"][key] for key in sorted(record["evidence"])),
                }
            )
            for _, record in sorted(node_records.items())
        )
        edges = tuple(sorted(edge_records, key=lambda edge: edge.edge_id))
        status = SnapshotStatus.INCOMPLETE if warnings else SnapshotStatus.COMPLETE
        digest = projection_content_digest(nodes, edges)
        snapshot_id = stable_snapshot_id(scope, temporal, source_revision, digest, GRAPH_SCHEMA_VERSION)
        manifest = GraphSnapshotManifest(
            snapshot_id=snapshot_id,
            schema_version=GRAPH_SCHEMA_VERSION,
            source_revision=source_revision,
            scope=scope,
            temporal=temporal,
            node_count=len(nodes),
            edge_count=len(edges),
            content_digest=digest,
            status=status,
            warnings=tuple(warnings),
        )
        return GraphProjection(manifest=manifest, nodes=nodes, edges=edges)
