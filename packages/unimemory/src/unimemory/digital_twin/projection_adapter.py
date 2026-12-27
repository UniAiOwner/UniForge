"""Weighted, hub-pruned ProjectDigitalTwin -> Uni-GIF GraphProjection adapter + PPR."""

from __future__ import annotations

import hashlib
import json
import re
from datetime import UTC, datetime
from typing import Dict, List, Sequence, Tuple

from unimemory.digital_twin.models import ProjectDigitalTwin
from unimemory.graph_intelligence.contracts import (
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
)

MIN_EFFECTIVE_WEIGHT = 0.05


def _safe_project_id(raw: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]", "_", raw or "project").strip("._-")
    if not cleaned:
        return "project"
    return cleaned[:64]


class TwinToGraphProjectionAdapter:
    """Projects an active, weighted, hub-pruned ProjectDigitalTwin to a read-only GraphProjection."""

    @staticmethod
    def to_projection(
        twin: ProjectDigitalTwin,
        *,
        min_effective_weight: float = MIN_EFFECTIVE_WEIGHT,
    ) -> GraphProjection:
        pid = _safe_project_id(twin.project_id)
        scope = ProjectionScope(kind=ScopeKind.PROJECT, project_id=pid)
        ts_now = datetime.now(UTC).isoformat()

        active_entities = {
            eid: ent
            for eid, ent in twin.entities.items()
            if not ent.deleted and not ent.metadata.get("volatile_runtime_state", False)
        }

        nodes: List[GraphNode] = []
        for eid in sorted(active_entities):
            ent = active_entities[eid]
            nodes.append(
                GraphNode(
                    node_id=eid,
                    scope=scope,
                    node_type=ent.entity_type.value,
                    canonical_key=eid,
                    display_name=ent.name or eid,
                    description=ent.path or "",
                    attributes={
                        "freshness": ent.freshness.value,
                        "salience": ent.salience,
                        "in_degree": ent.in_degree,
                        "out_degree": ent.out_degree,
                        "is_hub": ent.is_hub,
                        "is_derived": ent.is_derived,
                        "path": ent.path,
                    },
                    evidence=(
                        EvidenceReference(
                            source_kind="digital_twin",
                            source_id=eid,
                            source_revision=ent.sha256 or "",
                            provenance="ProjectDigitalTwin",
                            authority="structural_scan",
                            locator=ent.path or "",
                        ),
                    ),
                )
            )

        active_ids = set(active_entities.keys())
        edges: List[GraphEdge] = []
        seen_edge_ids: set[str] = set()
        for idx, rel in enumerate(
            sorted(
                twin.relations,
                key=lambda r: (r.source_id, r.target_id, r.relation_type.value),
            )
        ):
            if rel.source_id not in active_ids or rel.target_id not in active_ids:
                continue
            if rel.metadata.get("volatile_runtime_state", False):
                continue
            if rel.effective_weight < min_effective_weight:
                continue
            edge_key = f"{rel.source_id}|{rel.relation_type.value}|{rel.target_id}"
            edge_id = f"e:{hashlib.sha256(edge_key.encode('utf-8')).hexdigest()[:16]}"
            if edge_id in seen_edge_ids:
                continue
            seen_edge_ids.add(edge_id)
            edges.append(
                GraphEdge(
                    edge_id=edge_id,
                    scope=scope,
                    source_node_id=rel.source_id,
                    target_node_id=rel.target_id,
                    predicate=rel.relation_type.value,
                    confidence=min(1.0, max(0.0, rel.effective_weight)),
                    fact_id=edge_id,
                    valid_from=ts_now,
                    provenance="ProjectDigitalTwin",
                    authority="structural_scan",
                    attributes={
                        "weight": rel.weight,
                        "effective_weight": rel.effective_weight,
                        "freshness": rel.freshness.value,
                    },
                )
            )

        nodes_tuple = tuple(nodes)
        edges_tuple = tuple(edges)
        twin_digest = twin.snapshot_digest()
        manifest = GraphSnapshotManifest(
            snapshot_id=f"twin:{pid}:{twin_digest[:12]}",
            source_revision=twin_digest[:12],
            scope=scope,
            temporal=TemporalSelector(),
            created_at=ts_now,
            node_count=len(nodes_tuple),
            edge_count=len(edges_tuple),
            content_digest=projection_content_digest(nodes_tuple, edges_tuple),
            status=SnapshotStatus.COMPLETE,
        )
        return GraphProjection(
            manifest=manifest,
            nodes=nodes_tuple,
            edges=edges_tuple,
        )


def score_structural_ppr(
    projection: GraphProjection,
    seed_ids: Sequence[str],
    *,
    damping: float = 0.85,
    iterations: int = 20,
    top_k: int = 10,
    exclude_hubs: bool = True,
) -> List[Tuple[str, float]]:
    """Deterministic weighted Personalized PageRank over non-hub GraphProjection nodes."""
    node_map = {n.node_id: n for n in projection.nodes}
    valid_seeds = [s for s in seed_ids if s in node_map]
    if not valid_seeds:
        return []

    hub_ids = (
        {n.node_id for n in projection.nodes if n.attributes.get("is_hub", False)}
        if exclude_hubs
        else set()
    )

    adj: Dict[str, List[Tuple[str, float]]] = {}
    for edge in projection.edges:
        u, v = edge.source_node_id, edge.target_node_id
        if exclude_hubs and (u in hub_ids or v in hub_ids):
            continue
        w = float(edge.attributes.get("effective_weight", edge.confidence))
        adj.setdefault(u, []).append((v, w))
        adj.setdefault(v, []).append((u, w))

    personalization: Dict[str, float] = {s: 1.0 / len(valid_seeds) for s in valid_seeds}
    scores: Dict[str, float] = {nid: personalization.get(nid, 0.0) for nid in node_map}

    for _ in range(iterations):
        next_scores: Dict[str, float] = {
            nid: (1.0 - damping) * personalization.get(nid, 0.0) for nid in node_map
        }
        for u, neighbors in adj.items():
            total_w = sum(w for _, w in neighbors)
            if total_w <= 0.0:
                continue
            mass = damping * scores.get(u, 0.0)
            for v, w in neighbors:
                next_scores[v] = next_scores.get(v, 0.0) + mass * (w / total_w)
        scores = next_scores

    ranked = sorted(
        ((nid, round(sc, 8)) for nid, sc in scores.items() if sc > 0.0 and nid not in hub_ids),
        key=lambda item: (-item[1], item[0]),
    )
    return ranked[:top_k]
