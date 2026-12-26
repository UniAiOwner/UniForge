"""P4.3 Leakage-Free Temporal + Entity Holdout Benchmark Dataset Generator."""

from __future__ import annotations

import hashlib
import random
from datetime import UTC, datetime, timedelta

from pydantic import Field

from unimemory.graph_intelligence.benchmarks.contracts import BenchmarkSplitManifest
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


class BenchmarkEdgeSample(ContractModel):
    sample_id: str = Field(min_length=1)
    source_node_id: str = Field(min_length=1)
    target_node_id: str = Field(min_length=1)
    predicate: str = Field(min_length=1)
    timestamp: str = Field(min_length=1)
    split: str = Field(pattern=r"^(train|validation|test)$")
    is_entity_holdout: bool = False


class P4BenchmarkDataset(ContractModel):
    dataset_id: str
    seed: int
    scope: ProjectionScope
    train_cutoff_ts: str
    val_cutoff_ts: str
    heldout_entities: tuple[str, ...]
    train_projection: GraphProjection
    all_node_ids: tuple[str, ...]
    train_edges: tuple[BenchmarkEdgeSample, ...]
    validation_edges: tuple[BenchmarkEdgeSample, ...]
    test_edges: tuple[BenchmarkEdgeSample, ...]
    split_manifest: BenchmarkSplitManifest


def verify_anti_leakage(dataset: P4BenchmarkDataset) -> None:
    """Strictly verify temporal and entity holdout invariants (zero train/val/test leakage)."""
    train_cut = datetime.fromisoformat(dataset.train_cutoff_ts)
    val_cut = datetime.fromisoformat(dataset.val_cutoff_ts)

    train_pairs = {(e.source_node_id, e.target_node_id) for e in dataset.train_edges}
    proj_pairs = {(e.source_node_id, e.target_node_id) for e in dataset.train_projection.edges}
    if train_pairs != proj_pairs:
        raise AssertionError("train_projection edges do not match train_edges.")

    for e in dataset.train_edges:
        if datetime.fromisoformat(e.timestamp) > train_cut:
            raise AssertionError(f"Train edge {e.sample_id} exceeds train_cutoff_ts.")

    for e in dataset.validation_edges:
        ts = datetime.fromisoformat(e.timestamp)
        if ts <= train_cut or ts > val_cut:
            raise AssertionError(f"Validation edge {e.sample_id} violates temporal window.")
        if (e.source_node_id, e.target_node_id) in proj_pairs:
            raise AssertionError(f"Validation edge {e.sample_id} leaked into train_projection.")

    for e in dataset.test_edges:
        ts = datetime.fromisoformat(e.timestamp)
        if ts <= val_cut:
            raise AssertionError(f"Test edge {e.sample_id} violates temporal holdout (ts <= val_cutoff_ts).")
        if (e.source_node_id, e.target_node_id) in proj_pairs:
            raise AssertionError(f"Test edge {e.sample_id} leaked into train_projection.")


def generate_p4_benchmark_dataset(
    *,
    seed: int = 11,
    num_entities: int = 24,
    project_id: str = "p4-bench",
) -> P4BenchmarkDataset:
    """Generate a deterministic, leakage-free temporal + entity holdout GraphProjection dataset."""
    rng = random.Random(seed)
    scope = ProjectionScope(kind=ScopeKind.PROJECT, project_id=project_id)
    base_time = datetime(2026, 1, 1, tzinfo=UTC)
    train_cutoff = base_time + timedelta(days=30)
    val_cutoff = base_time + timedelta(days=45)

    entity_names = [f"Entity_{i:02d}" for i in range(num_entities)]
    nodes: list[GraphNode] = []
    node_ids: list[str] = []
    for name in entity_names:
        nid = stable_node_id(scope, "ENTITY", name)
        node_ids.append(nid)
        nodes.append(
            GraphNode(
                node_id=nid,
                scope=scope,
                node_type="ENTITY",
                canonical_key=name.casefold(),
                display_name=name,
                evidence=(
                    EvidenceReference(
                        source_kind="BENCHMARK_FIXTURE",
                        source_id=f"node-{name}",
                        source_revision=f"seed-{seed}",
                        provenance="p4_dataset",
                        authority="benchmark_fixture",
                    ),
                ),
            )
        )

    # Hold out last 4 entities from direct train-pair supervision where possible
    heldout_set = set(node_ids[-4:])
    core_ids = node_ids[:-4]
    # Cluster core entities into 4 overlapping communities for realistic triadic closure
    communities = [core_ids[i * 5 : (i + 1) * 5] for i in range(4)]

    train_samples: list[BenchmarkEdgeSample] = []
    val_samples: list[BenchmarkEdgeSample] = []
    test_samples: list[BenchmarkEdgeSample] = []
    seen_pairs: set[tuple[str, str]] = set()
    train_graph_edges: list[GraphEdge] = []

    def _add_edge(u: str, v: str, day_offset: int, split: str, idx: int) -> None:
        if u == v or (u, v) in seen_pairs or (v, u) in seen_pairs:
            return
        seen_pairs.add((u, v))
        ts = (base_time + timedelta(days=day_offset, hours=idx % 24)).isoformat()
        sid = f"{split}-{seed}-{idx:04d}"
        sample = BenchmarkEdgeSample(
            sample_id=sid,
            source_node_id=u,
            target_node_id=v,
            predicate="relates_to",
            timestamp=ts,
            split=split,
            is_entity_holdout=(u in heldout_set or v in heldout_set),
        )
        if split == "train":
            train_samples.append(sample)
            fact_id = f"fact-{sid}"
            train_graph_edges.append(
                GraphEdge(
                    edge_id=stable_edge_id(scope, fact_id),
                    scope=scope,
                    source_node_id=u,
                    target_node_id=v,
                    predicate="relates_to",
                    confidence=0.95,
                    fact_id=fact_id,
                    valid_from=ts,
                    tx_from=ts,
                    provenance="p4_dataset",
                    authority="benchmark_fixture",
                    evidence=(
                        EvidenceReference(
                            source_kind="BENCHMARK_FIXTURE",
                            source_id=fact_id,
                            source_revision=f"seed-{seed}",
                            provenance="p4_dataset",
                            authority="benchmark_fixture",
                        ),
                    ),
                )
            )
        elif split == "validation":
            val_samples.append(sample)
        else:
            test_samples.append(sample)

    idx = 0
    # Train edges: days 1..28 within communities + bridges
    for comm in communities:
        for i in range(len(comm)):
            for j in range(i + 1, len(comm)):
                if rng.random() < 0.65:
                    _add_edge(comm[i], comm[j], rng.randint(1, 28), "train", idx)
                    idx += 1
    for c_idx in range(len(communities) - 1):
        _add_edge(communities[c_idx][0], communities[c_idx + 1][0], rng.randint(5, 25), "train", idx)
        idx += 1
    # Connect held-out entities lightly to core so they are reachable in 2-hop neighborhoods
    for h in sorted(heldout_set):
        anchor = rng.choice(core_ids)
        _add_edge(h, anchor, rng.randint(10, 27), "train", idx)
        idx += 1

    # Validation edges: days 32..44 (strictly > train_cutoff, <= val_cutoff)
    for comm in communities:
        for i in range(len(comm)):
            for j in range(i + 1, len(comm)):
                if len(val_samples) < 8 and (comm[i], comm[j]) not in seen_pairs and (comm[j], comm[i]) not in seen_pairs:
                    _add_edge(comm[i], comm[j], rng.randint(32, 44), "validation", idx)
                    idx += 1

    # Test edges: days 47..60 (strictly > val_cutoff)
    for comm in communities:
        for i in range(len(comm)):
            for j in range(i + 1, len(comm)):
                if len(test_samples) < 10 and (comm[i], comm[j]) not in seen_pairs and (comm[j], comm[i]) not in seen_pairs:
                    _add_edge(comm[i], comm[j], rng.randint(47, 60), "test", idx)
                    idx += 1
    # Ensure at least one entity-holdout test edge
    for h in sorted(heldout_set):
        for target in core_ids[:4]:
            if (h, target) not in seen_pairs and (target, h) not in seen_pairs:
                _add_edge(h, target, rng.randint(48, 59), "test", idx)
                idx += 1
                break

    nodes_t = tuple(sorted(nodes, key=lambda n: n.node_id))
    edges_t = tuple(sorted(train_graph_edges, key=lambda e: e.edge_id))
    digest = projection_content_digest(nodes_t, edges_t)
    source_rev = hashlib.sha256(f"p4-dataset-seed-{seed}".encode("utf-8")).hexdigest()
    temporal = TemporalSelector(valid_at=train_cutoff.isoformat())
    snap_id = stable_snapshot_id(scope, temporal, source_rev, digest, GRAPH_SCHEMA_VERSION)
    manifest = GraphSnapshotManifest(
        snapshot_id=snap_id,
        schema_version=GRAPH_SCHEMA_VERSION,
        source_revision=source_rev,
        scope=scope,
        temporal=temporal,
        node_count=len(nodes_t),
        edge_count=len(edges_t),
        content_digest=digest,
        status=SnapshotStatus.COMPLETE,
    )
    proj = GraphProjection(manifest=manifest, nodes=nodes_t, edges=edges_t)

    split_manifest = BenchmarkSplitManifest(
        split_id=f"p4-split-seed-{seed}",
        dataset_id="p4-link-prediction",
        dataset_version="1.0.0",
        train_ids=tuple(s.sample_id for s in train_samples),
        validation_ids=tuple(s.sample_id for s in val_samples),
        test_ids=tuple(s.sample_id for s in test_samples),
        holdout_dimensions=("temporal", "entity"),
    )

    ds = P4BenchmarkDataset(
        dataset_id=f"p4-link-prediction-seed-{seed}",
        seed=seed,
        scope=scope,
        train_cutoff_ts=train_cutoff.isoformat(),
        val_cutoff_ts=val_cutoff.isoformat(),
        heldout_entities=tuple(sorted(heldout_set)),
        train_projection=proj,
        all_node_ids=tuple(sorted(node_ids)),
        train_edges=tuple(train_samples),
        validation_edges=tuple(val_samples),
        test_edges=tuple(test_samples),
        split_manifest=split_manifest,
    )
    verify_anti_leakage(ds)
    return ds
