"""P3.1–P3.4 tests: Engine contracts, capability registry, compatibility, and deterministic adapter."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from unimemory.db import run_migrations
from unimemory.graph_intelligence.contracts import ProjectionScope, ScopeKind
from unimemory.graph_intelligence.engines import (
    CompatibilityError,
    DeterministicGraphEngine,
    EngineCapability,
    EngineCapabilityRegistry,
    EngineTaskKind,
    IntelligenceRequest,
    validate_request_compatibility,
)
from unimemory.graph_intelligence.projection.builder import GraphProjectionBuilder


def _build_triangle_projection(tmp_path: Path):
    db_path = tmp_path / "tri.db"
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    run_migrations(conn)
    # A -> B, C -> B, A -> D, C -> D  ==> (A, C) share 2 common neighbors {B, D}
    rows = [
        ("f1", "Alice", "works_with", "Bob", 0.95, "2026-12-01T00:00:00Z", None, 1, "2026-12-01T00:00:00Z", None, "src-1", "verified"),
        ("f2", "Carol", "works_with", "Bob", 0.92, "2026-12-01T00:00:00Z", None, 1, "2026-12-01T00:00:00Z", None, "src-2", "verified"),
        ("f3", "Alice", "works_with", "Dave", 0.90, "2026-12-01T00:00:00Z", None, 1, "2026-12-01T00:00:00Z", None, "src-3", "verified"),
        ("f4", "Carol", "works_with", "Dave", 0.88, "2026-12-01T00:00:00Z", None, 1, "2026-12-01T00:00:00Z", None, "src-4", "verified"),
    ]
    conn.executemany(
        """
        INSERT INTO semantic_triplets (
            fact_id, subject, predicate, object, confidence,
            valid_from, valid_to, is_current, tx_from, tx_to, provenance, authority
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        rows,
    )
    conn.commit()
    conn.close()
    return GraphProjectionBuilder.build_global(db_path)


def test_registry_and_compatibility_rejections(tmp_path: Path) -> None:
    proj = _build_triangle_projection(tmp_path)
    reg = EngineCapabilityRegistry()
    reg.register(DeterministicGraphEngine.CAPABILITY)
    assert reg.get(DeterministicGraphEngine.ENGINE_ID) == DeterministicGraphEngine.CAPABILITY
    assert len(reg.find_for_task(EngineTaskKind.ADAMIC_ADAR)) == 1

    # Unsupported task rejected
    bad_task_req = IntelligenceRequest(
        request_id="req-bad-task",
        task=EngineTaskKind.NODE_RANKING,
        snapshot_id=proj.manifest.snapshot_id,
        source_revision=proj.manifest.source_revision,
        scope=proj.manifest.scope,
    )
    with pytest.raises(CompatibilityError, match="does not support task"):
        validate_request_compatibility(bad_task_req, DeterministicGraphEngine.CAPABILITY, proj)

    # Scope mismatch rejected
    bad_scope_req = IntelligenceRequest(
        request_id="req-bad-scope",
        task=EngineTaskKind.COMMON_NEIGHBORS,
        snapshot_id=proj.manifest.snapshot_id,
        source_revision=proj.manifest.source_revision,
        scope=ProjectionScope(kind=ScopeKind.PROJECT, project_id="other-proj"),
    )
    with pytest.raises(CompatibilityError, match="scope"):
        validate_request_compatibility(bad_scope_req, DeterministicGraphEngine.CAPABILITY, proj)

    # Snapshot mismatch rejected
    bad_snap_req = IntelligenceRequest(
        request_id="req-bad-snap",
        task=EngineTaskKind.COMMON_NEIGHBORS,
        snapshot_id="snap-stale",
        source_revision=proj.manifest.source_revision,
        scope=proj.manifest.scope,
    )
    with pytest.raises(CompatibilityError, match="Snapshot mismatch"):
        validate_request_compatibility(bad_snap_req, DeterministicGraphEngine.CAPABILITY, proj)

    # Node limit exceeded rejected
    tiny_cap = EngineCapability(
        engine_id="tiny",
        engine_version="1.0.0",
        supported_tasks=(EngineTaskKind.COMMON_NEIGHBORS,),
        max_nodes=1,
    )
    ok_req = IntelligenceRequest(
        request_id="req-ok",
        task=EngineTaskKind.COMMON_NEIGHBORS,
        snapshot_id=proj.manifest.snapshot_id,
        source_revision=proj.manifest.source_revision,
        scope=proj.manifest.scope,
    )
    with pytest.raises(CompatibilityError, match="max_nodes"):
        validate_request_compatibility(ok_req, tiny_cap, proj)


def test_deterministic_engine_link_prediction_and_score_separation(tmp_path: Path) -> None:
    proj = _build_triangle_projection(tmp_path)
    by_name = {n.display_name: n.node_id for n in proj.nodes}
    engine = DeterministicGraphEngine()

    for task in (
        EngineTaskKind.COMMON_NEIGHBORS,
        EngineTaskKind.ADAMIC_ADAR,
        EngineTaskKind.RESOURCE_ALLOCATION,
    ):
        req = IntelligenceRequest(
            request_id=f"req-{task.value}",
            task=task,
            snapshot_id=proj.manifest.snapshot_id,
            source_revision=proj.manifest.source_revision,
            scope=proj.manifest.scope,
            source_node_id=by_name["Alice"],
            target_node_ids=(by_name["Carol"],),
            top_k=5,
        )
        res = engine.predict(req, proj)
        assert res.fallback_used is False
        assert res.snapshot_id == proj.manifest.snapshot_id
        assert res.source_revision == proj.manifest.source_revision
        assert len(res.candidates) == 1
        cand = res.candidates[0]
        assert cand.source_node_id == by_name["Alice"]
        assert cand.target_node_id == by_name["Carol"]
        assert cand.raw_score > 0.0
        assert 0.0 < cand.calibrated_confidence <= 1.0
        assert cand.raw_score != cand.calibrated_confidence
        assert cand.source_authority == "derived:deterministic_graph_topology"
        assert len(cand.evidence) >= 2
