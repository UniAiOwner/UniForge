"""P5.1–P5.3 Temporal Event-Sequence Dataset, Ordering & Historical Graph Reconstruction."""

from __future__ import annotations

import hashlib
import random
from datetime import UTC, datetime, timedelta

from pydantic import Field

from unimemory.graph_intelligence.contracts import (
    GRAPH_SCHEMA_VERSION,
    ContractModel,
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


class TemporalOrderingError(ValueError):
    """Raised when temporal events violate monotonic ordering or timestamp invariants."""


class FutureLeakageError(AssertionError):
    """Raised when a training/query view observes events after its as_of cutoff."""


class TemporalEvent(ContractModel):
    event_id: str = Field(min_length=1)
    seq: int = Field(ge=0)
    source_node_id: str = Field(min_length=1)
    target_node_id: str = Field(min_length=1)
    predicate: str = Field(min_length=1)
    valid_from: str = Field(min_length=1)
    valid_to: str | None = None
    tx_from: str = Field(min_length=1)
    tx_to: str | None = None
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    provenance: str = "temporal_log"
    authority: str = "verified"


class TemporalDataset(ContractModel):
    dataset_id: str
    seed: int
    scope: ProjectionScope
    cutoff_valid_at: str
    cutoff_tx_at: str
    nodes: tuple[GraphNode, ...]
    events: tuple[TemporalEvent, ...]
    train_events: tuple[TemporalEvent, ...]
    test_events: tuple[TemporalEvent, ...]


def _parse_iso(ts: str) -> datetime:
    dt = datetime.fromisoformat(ts)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt


def validate_event_ordering(events: tuple[TemporalEvent, ...] | list[TemporalEvent]) -> None:
    """Ensure event sequence numbers are strictly increasing and timestamps are non-decreasing."""
    prev_seq = -1
    prev_tx: datetime | None = None
    for ev in events:
        if ev.seq <= prev_seq:
            raise TemporalOrderingError(f"Non-monotonic event seq {ev.seq} <= {prev_seq} at {ev.event_id}.")
        vf = _parse_iso(ev.valid_from)
        tf = _parse_iso(ev.tx_from)
        if ev.valid_to is not None and _parse_iso(ev.valid_to) <= vf:
            raise TemporalOrderingError(f"Event {ev.event_id} has valid_to <= valid_from.")
        if ev.tx_to is not None and _parse_iso(ev.tx_to) <= tf:
            raise TemporalOrderingError(f"Event {ev.event_id} has tx_to <= tx_from.")
        if prev_tx is not None and tf < prev_tx:
            raise TemporalOrderingError(f"Event {ev.event_id} tx_from {ev.tx_from} regressed before {prev_tx.isoformat()}.")
        prev_seq = ev.seq
        prev_tx = tf


def verify_no_future_leakage(
    projection: GraphProjection,
    *,
    as_of_valid: str,
    as_of_tx: str | None = None,
) -> None:
    """Verify no edge in a historical projection originates after the as_of valid/tx cutoff."""
    v_cut = _parse_iso(as_of_valid)
    t_cut = _parse_iso(as_of_tx) if as_of_tx is not None else None
    for edge in projection.edges:
        if _parse_iso(edge.valid_from) > v_cut:
            raise FutureLeakageError(f"Future valid_from leakage in edge {edge.fact_id}: {edge.valid_from} > {as_of_valid}")
        if t_cut is not None and edge.tx_from is not None and _parse_iso(edge.tx_from) > t_cut:
            raise FutureLeakageError(f"Future tx_from leakage in edge {edge.fact_id}: {edge.tx_from} > {as_of_tx}")


def reconstruct_historical_graph(
    dataset: TemporalDataset,
    *,
    as_of_valid: str,
    as_of_tx: str | None = None,
) -> GraphProjection:
    """Reconstruct a deterministic read-only GraphProjection as of (as_of_valid, as_of_tx)."""
    validate_event_ordering(dataset.events)
    v_cut = _parse_iso(as_of_valid)
    t_cut = _parse_iso(as_of_tx) if as_of_tx is not None else None

    edges: list[GraphEdge] = []
    node_evidence: dict[str, list[EvidenceReference]] = {}
    for ev in dataset.events:
        vf = _parse_iso(ev.valid_from)
        if vf > v_cut:
            continue
        if ev.valid_to is not None and _parse_iso(ev.valid_to) <= v_cut:
            continue
        tf = _parse_iso(ev.tx_from)
        if t_cut is not None:
            if tf > t_cut:
                continue
            if ev.tx_to is not None and _parse_iso(ev.tx_to) <= t_cut:
                continue

        ev_ref = EvidenceReference(
            source_kind="TEMPORAL_EVENT",
            source_id=ev.event_id,
            source_revision=f"seq:{ev.seq}",
            provenance=ev.provenance,
            authority=ev.authority,
            locator=f"valid_from:{ev.valid_from};tx_from:{ev.tx_from}",
        )
        node_evidence.setdefault(ev.source_node_id, []).append(ev_ref)
        node_evidence.setdefault(ev.target_node_id, []).append(ev_ref)
        edges.append(
            GraphEdge(
                edge_id=stable_edge_id(dataset.scope, ev.event_id),
                scope=dataset.scope,
                source_node_id=ev.source_node_id,
                target_node_id=ev.target_node_id,
                predicate=ev.predicate,
                confidence=ev.confidence,
                fact_id=ev.event_id,
                valid_from=ev.valid_from,
                valid_to=ev.valid_to,
                tx_from=ev.tx_from,
                tx_to=ev.tx_to,
                provenance=ev.provenance,
                authority=ev.authority,
                lifecycle_status="active",
                evidence=(ev_ref,),
            )
        )

    nodes_out: list[GraphNode] = []
    for n in sorted(dataset.nodes, key=lambda x: x.node_id):
        evs = tuple(node_evidence.get(n.node_id, ()))
        nodes_out.append(n.model_copy(update={"evidence": evs or n.evidence}))

    nodes_t = tuple(nodes_out)
    edges_t = tuple(sorted(edges, key=lambda e: e.edge_id))
    digest = projection_content_digest(nodes_t, edges_t)
    src_rev = hashlib.sha256(f"{dataset.dataset_id}:{as_of_valid}:{as_of_tx}".encode("utf-8")).hexdigest()
    temporal = TemporalSelector(valid_at=as_of_valid, tx_at=as_of_tx)
    snap_id = stable_snapshot_id(dataset.scope, temporal, src_rev, digest, GRAPH_SCHEMA_VERSION)
    manifest = GraphSnapshotManifest(
        snapshot_id=snap_id,
        schema_version=GRAPH_SCHEMA_VERSION,
        source_revision=src_rev,
        scope=dataset.scope,
        temporal=temporal,
        node_count=len(nodes_t),
        edge_count=len(edges_t),
        content_digest=digest,
        status=SnapshotStatus.COMPLETE,
    )
    proj = GraphProjection(manifest=manifest, nodes=nodes_t, edges=edges_t)
    verify_no_future_leakage(proj, as_of_valid=as_of_valid, as_of_tx=as_of_tx)
    return proj


def generate_temporal_dataset(*, seed: int = 11, num_entities: int = 18) -> TemporalDataset:
    """Generate a deterministic bitemporal event sequence with train/test temporal cutoff."""
    rng = random.Random(seed)
    scope = ProjectionScope(kind=ScopeKind.PROJECT, project_id=f"p5-temporal-{seed}")
    base = datetime(2026, 1, 1, tzinfo=UTC)
    nodes: list[GraphNode] = []
    nids: list[str] = []
    for i in range(num_entities):
        name = f"Service_{i:02d}"
        nid = stable_node_id(scope, "ENTITY", name)
        nids.append(nid)
        nodes.append(
            GraphNode(
                node_id=nid,
                scope=scope,
                node_type="ENTITY",
                canonical_key=name.casefold(),
                display_name=name,
                evidence=(
                    EvidenceReference(
                        source_kind="TEMPORAL_NODE",
                        source_id=f"node-{name}",
                        source_revision=f"seed-{seed}",
                        provenance="p5_temporal",
                        authority="verified",
                    ),
                ),
            )
        )

    events: list[TemporalEvent] = []
    seen_triples: set[tuple[str, str, str]] = set()
    seq = 0

    def _emit(u: str, v: str, pred: str, day: int) -> None:
        nonlocal seq
        if u == v or (u, pred, v) in seen_triples:
            return
        seen_triples.add((u, pred, v))
        vf = (base + timedelta(days=day, hours=seq % 12)).isoformat()
        tf = (base + timedelta(days=day, hours=(seq % 12) + 1)).isoformat()
        events.append(
            TemporalEvent(
                event_id=f"tev-{seed}-{seq:04d}",
                seq=seq,
                source_node_id=u,
                target_node_id=v,
                predicate=pred,
                valid_from=vf,
                tx_from=tf,
                confidence=0.95,
            )
        )
        seq += 1

    # Days 1..25: establish cyclic 2-hop chains (u -depends_on-> w -calls-> v) -> future (u -impacts-> v)
    raw_train: list[tuple[str, str, str, int]] = []
    for i in range(0, num_entities - 3, 3):
        u, w, v = nids[i], nids[i + 1], nids[i + 2]
        raw_train.append((u, w, "depends_on", 2 + i))
        raw_train.append((w, v, "calls", 4 + i))
        if i + 3 < num_entities:
            raw_train.append((u, nids[i + 3], "depends_on", 6 + i))
            raw_train.append((nids[i + 3], v, "calls", 8 + i))
        alt = nids[(i + 5) % num_entities]
        if rng.random() < 0.7:
            raw_train.append((w, alt, "notifies", 10 + i))

    for u, v, pred, day in sorted(raw_train, key=lambda item: (item[3], item[0], item[2], item[1])):
        _emit(u, v, pred, day)

    cutoff_dt = base + timedelta(days=30)
    cutoff_tx_dt = base + timedelta(days=30, hours=12)

    # Days 32..45: future target events following the time-ordered 2-hop rule
    for i in range(0, num_entities - 3, 3):
        u, v = nids[i], nids[i + 2]
        _emit(u, v, "impacts", 32 + i)

    validate_event_ordering(events)
    train_evs = tuple(e for e in events if _parse_iso(e.valid_from) <= cutoff_dt)
    test_evs = tuple(e for e in events if _parse_iso(e.valid_from) > cutoff_dt)
    return TemporalDataset(
        dataset_id=f"p5-temporal-seed-{seed}",
        seed=seed,
        scope=scope,
        cutoff_valid_at=cutoff_dt.isoformat(),
        cutoff_tx_at=cutoff_tx_dt.isoformat(),
        nodes=tuple(nodes),
        events=tuple(events),
        train_events=train_evs,
        test_events=test_evs,
    )
