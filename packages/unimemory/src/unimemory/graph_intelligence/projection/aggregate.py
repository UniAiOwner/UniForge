"""Consent- and approval-gated projection of sanitized GlobalIntelligence aggregates.

This adapter never reads project intelligence databases or emits contributor identities.
It reads only the governed global layer and a read-only project registry.
"""
from __future__ import annotations

import hashlib
import sqlite3
from pathlib import Path
from typing import Any

from unimemory.graph_intelligence.contracts import (
    GRAPH_SCHEMA_VERSION,
    EvidenceReference,
    GraphNode,
    GraphProjection,
    GraphSnapshotManifest,
    ProjectionScope,
    ScopeKind,
    SnapshotStatus,
    TemporalSelector,
    projection_content_digest,
    stable_node_id,
    stable_snapshot_id,
)
from unimemory.project_intelligence.global_intelligence import (
    GlobalGovernanceError,
    GlobalIntelligenceLayer,
)


class ApprovedAggregateProjectionBuilder:
    """Build a disposable aggregate projection after independent UPIS approval checks.

    Approval is verified against both the GlobalIntelligence aggregate ledger and the
    UniGov trusted human-approval database. The approval is bound to the current aggregate
    content/consent revision and credential provenance; no actor string, callback or boolean
    can bypass the persisted UniGov decision.
    """

    @classmethod
    def build(
        cls,
        global_layer: GlobalIntelligenceLayer,
        registry: Any,
        *,
        aggregate_id: str,
        approval_reference: str,
        governance_db_path: Path | str,
        max_nodes: int = 10_000,
    ) -> GraphProjection:
        if not isinstance(global_layer, GlobalIntelligenceLayer) or not global_layer.read_only:
            raise ValueError("aggregate projection requires a read-only GlobalIntelligenceLayer")
        if registry is None or not getattr(registry, "read_only", False):
            raise ValueError("aggregate projection requires a read-only ProjectRegistry")
        if Path(global_layer.global_db_path).resolve() != Path(registry.global_db_path).resolve():
            raise ValueError("GlobalIntelligenceLayer and ProjectRegistry must share the same global database")
        if not aggregate_id.strip() or not approval_reference.strip():
            raise ValueError("aggregate_id and approval_reference are required")
        if not Path(governance_db_path).is_file() or Path(governance_db_path).is_symlink():
            raise GlobalGovernanceError("trusted UniGov governance database is missing or unsafe")
        if max_nodes < 1:
            raise ValueError("max_nodes must be positive")

        # Build an in-memory allowlist of opaque contributor digests for projects whose
        # sharing policy is currently active. Raw project identifiers never enter output.
        active_projects: dict[str, str] = {}
        for project in registry.list_projects():
            project_id = str(project.get("project_id", ""))
            if not project_id:
                continue
            policy = global_layer.get_sharing_policy(project_id)
            if policy.authorized and not policy.withdrawn_at:
                active_projects[global_layer._contributor_digest(project_id)] = project_id
        active_digests = set(active_projects)

        with global_layer._connect() as conn:
            cls._require_schema(conn)
            patterns = conn.execute(
                """
                SELECT pattern_key, category, title, description, contributor_count,
                       min_required_contributors, aggregation_revision, status
                FROM global_architectural_patterns
                WHERE status IN ('APPROVED', 'INDEXED')
                ORDER BY pattern_key ASC
                """
            ).fetchall()

            nodes: list[GraphNode] = []
            for pattern in patterns:
                pkey = str(pattern["pattern_key"])
                contributions = conn.execute(
                    """
                    SELECT contributor_digest, category, title, description,
                           lifecycle_status, sanitization_passed, approved_by, approved_at
                    FROM global_intelligence_contributions
                    WHERE pattern_key = ?
                      AND lifecycle_status IN ('APPROVED', 'AGGREGATED', 'INDEXED')
                      AND sanitization_passed = 1
                    ORDER BY contributor_digest ASC
                    """,
                    (pkey,),
                ).fetchall()
                eligible = [row for row in contributions if str(row["contributor_digest"]) in active_digests]
                eligible_digests = {str(row["contributor_digest"]) for row in eligible}
                required = max(global_layer.min_contributors, int(pattern["min_required_contributors"]))
                recorded_count = int(pattern["contributor_count"])

                # A published aggregate with stale counts or insufficient live consent is
                # not silently downgraded into a smaller projection.
                if len(eligible_digests) < required or len(eligible_digests) != recorded_count:
                    raise GlobalGovernanceError(
                        f"Aggregate pattern {hashlib.sha256(pkey.encode()).hexdigest()[:12]} "
                        "does not satisfy its live consent/contributor threshold"
                    )
                for contribution in eligible:
                    if not str(contribution["approved_by"]).strip() or not str(contribution["approved_at"]).strip():
                        raise GlobalGovernanceError("Aggregate contains a contribution without human approval provenance")
                    if (
                        str(contribution["category"]) != str(pattern["category"])
                        or str(contribution["title"]) != str(pattern["title"])
                        or str(contribution["description"]) != str(pattern["description"])
                    ):
                        raise GlobalGovernanceError("Aggregate content does not match its approved contributions")
                    project_id = active_projects[str(contribution["contributor_digest"])]
                    reasons = global_layer.sanitize_and_validate(
                        project_id=project_id,
                        category=str(contribution["category"]),
                        title=str(contribution["title"]),
                        description=str(contribution["description"]),
                    )
                    if reasons:
                        raise GlobalGovernanceError("Aggregate contribution failed current sanitization checks")

                safe_key = hashlib.sha256(pkey.encode("utf-8")).hexdigest()
                evidence = EvidenceReference(
                    source_kind="GLOBAL_INTELLIGENCE_PATTERN",
                    source_id=f"pattern_{safe_key[:24]}",
                    source_revision="",
                    provenance="SANITIZED_THRESHOLD_APPROVED_GLOBAL_INTELLIGENCE",
                    authority="HUMAN_APPROVED_CONTRIBUTIONS_AND_UPIS_AGGREGATE_APPROVAL",
                )
                nodes.append(
                    GraphNode(
                        node_id=stable_node_id(
                            ProjectionScope(
                                kind=ScopeKind.APPROVED_AGGREGATE,
                                aggregate_id=aggregate_id,
                                approval_reference=approval_reference,
                            ),
                            "GLOBAL_PATTERN",
                            safe_key,
                        ),
                        scope=ProjectionScope(
                            kind=ScopeKind.APPROVED_AGGREGATE,
                            aggregate_id=aggregate_id,
                            approval_reference=approval_reference,
                        ),
                        node_type="GLOBAL_PATTERN",
                        canonical_key=safe_key,
                        display_name=str(pattern["title"]),
                        description=str(pattern["description"]),
                        attributes={
                            "category": str(pattern["category"]),
                            "contributor_count": len(eligible_digests),
                            "min_required_contributors": required,
                            "aggregation_revision": int(pattern["aggregation_revision"]),
                        },
                        evidence=(evidence,),
                    )
                )

        if len(nodes) > max_nodes:
            raise GlobalGovernanceError(f"Aggregate projection exceeds max_nodes={max_nodes}")

        # Revisions bind the snapshot to both the approved content and current active
        # consent set. The source IDs/digests are never copied into the projection.
        try:
            source_revision = global_layer.get_aggregate_source_revision()
        except sqlite3.Error as exc:
            raise GlobalGovernanceError(
                "Legacy GlobalIntelligence schema lacks trusted source-provenance fields"
            ) from exc
        if not global_layer.verify_aggregate_projection_approval(
            aggregate_id=aggregate_id,
            approval_reference=approval_reference,
            source_revision=source_revision,
            governance_db_path=governance_db_path,
        ):
            raise GlobalGovernanceError(
                "UPIS aggregate approval is missing, revoked, stale, or bound to different content"
            )
        scope = ProjectionScope(
            kind=ScopeKind.APPROVED_AGGREGATE,
            aggregate_id=aggregate_id,
            approval_reference=approval_reference,
        )
        ordered_nodes = tuple(sorted(nodes, key=lambda node: node.node_id))
        edges = ()
        digest = projection_content_digest(ordered_nodes, edges)
        temporal = TemporalSelector()
        snapshot_id = stable_snapshot_id(scope, temporal, source_revision, digest, GRAPH_SCHEMA_VERSION)
        manifest = GraphSnapshotManifest(
            snapshot_id=snapshot_id,
            schema_version=GRAPH_SCHEMA_VERSION,
            source_revision=source_revision,
            scope=scope,
            temporal=temporal,
            node_count=len(ordered_nodes),
            edge_count=0,
            content_digest=digest,
            status=SnapshotStatus.COMPLETE,
        )
        return GraphProjection(manifest=manifest, nodes=ordered_nodes, edges=edges)

    @staticmethod
    def _require_schema(conn: sqlite3.Connection) -> None:
        required = {"global_sharing_policies", "global_intelligence_contributions", "global_architectural_patterns", "global_aggregate_approvals", "global_aggregate_approval_events"}
        existing = {
            str(row[0])
            for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        }
        missing = required - existing
        if missing:
            raise GlobalGovernanceError(f"GlobalIntelligence schema is incomplete: {', '.join(sorted(missing))}")
