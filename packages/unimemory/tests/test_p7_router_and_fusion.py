"""P7 Intelligence Router, Calibration & Evidence-Preserving Fusion Tests."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from unimemory.db import run_migrations
from unimemory.graph_intelligence import (
    EngineOutputRecord,
    GraphProjectionBuilder,
    IntelligenceDomain,
    IntelligenceRouter,
    UnsupportedTaskError,
    classify_intelligence_task,
    fuse_engine_results,
)
from unimemory.graph_intelligence.engines import (
    EngineCapability,
    EngineTaskKind,
    ExecutionPolicy,
    IntelligenceRequest,
    IntelligenceResult,
    PredictionCandidate,
    PyKEENAdapter,
)


def _build_p7_projection(tmp_path: Path):
    db_path = tmp_path / "p7.db"
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    run_migrations(conn)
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


def test_task_classification_and_unsupported_rejection() -> None:
    assert classify_intelligence_task("predict common neighbor link").domain == IntelligenceDomain.LINK_PREDICTION
    assert classify_intelligence_task("bitemporal impact over time").domain == IntelligenceDomain.TEMPORAL_REASONING
    assert classify_intelligence_task("node category classification").domain == IntelligenceDomain.NODE_CLASSIFICATION
    assert classify_intelligence_task("lightrag document theme retrieval").domain == IntelligenceDomain.DOCUMENT_RETRIEVAL
    assert classify_intelligence_task(EngineTaskKind.ADAMIC_ADAR).engine_task == EngineTaskKind.ADAMIC_ADAR

    with pytest.raises(UnsupportedTaskError):
        classify_intelligence_task("   ")
    with pytest.raises(UnsupportedTaskError):
        classify_intelligence_task("synthesize audio waveform")


def test_router_fallback_when_ml_engine_unavailable_or_fails(tmp_path: Path) -> None:
    proj = _build_p7_projection(tmp_path)
    alice = next(n for n in proj.nodes if n.display_name == "Alice")
    carol = next(n for n in proj.nodes if n.display_name == "Carol")

    router = IntelligenceRouter()
    ml_adapter = PyKEENAdapter()
    router.register_engine(ml_adapter.CAPABILITY, ml_adapter.predict, tier="T2")

    req = IntelligenceRequest(
        request_id="req-p7-fb",
        task=EngineTaskKind.LINK_PREDICTION,
        snapshot_id=proj.manifest.snapshot_id,
        source_revision=proj.manifest.source_revision,
        scope=proj.manifest.scope,
        source_node_id=alice.node_id,
        policy=ExecutionPolicy(allow_fallback=True),
    )

    fused = router.route_and_fuse(
        req,
        proj,
        preferred_engine_ids=(ml_adapter.ENGINE_ID,),
    )
    assert fused.fallback_used is True
    assert len(fused.raw_engine_outputs) == 2
    assert fused.raw_engine_outputs[0].error is not None
    assert fused.raw_engine_outputs[1].fallback_used is True
    assert len(fused.candidates) == 1
    assert fused.candidates[0].target_node_id == carol.node_id
    assert fused.candidates[0].evidence_count >= 2


def test_non_raw_addition_calibration_and_evidence_preserving_fusion(tmp_path: Path) -> None:
    proj = _build_p7_projection(tmp_path)
    alice = next(n for n in proj.nodes if n.display_name == "Alice")
    carol = next(n for n in proj.nodes if n.display_name == "Carol")
    ev = proj.edges[0].evidence[0]

    # Secondary engine with huge raw_score=500.0; fusion must NEVER raw-add to 502.0
    huge_raw_cap = EngineCapability(
        engine_id="secondary-scaled-engine",
        engine_version="1.0.0",
        supported_tasks=(EngineTaskKind.COMMON_NEIGHBORS, EngineTaskKind.LINK_PREDICTION),
    )

    def _secondary_runner(req: IntelligenceRequest, _proj) -> IntelligenceResult:
        return IntelligenceResult(
            request_id=req.request_id,
            task=req.task,
            snapshot_id=_proj.manifest.snapshot_id,
            source_revision=_proj.manifest.source_revision,
            scope=_proj.manifest.scope,
            engine_id="secondary-scaled-engine",
            engine_version="1.0.0",
            candidates=(
                PredictionCandidate(
                    source_node_id=alice.node_id,
                    target_node_id=carol.node_id,
                    predicate="predicted:common_neighbors",
                    raw_score=500.0,
                    calibrated_confidence=0.9,
                    source_authority="verified",
                    evidence=(ev,),
                ),
            ),
        )

    router = IntelligenceRouter()
    router.register_engine(huge_raw_cap, _secondary_runner, tier="T1")
    req = IntelligenceRequest(
        request_id="req-p7-fuse",
        task=EngineTaskKind.COMMON_NEIGHBORS,
        snapshot_id=proj.manifest.snapshot_id,
        source_revision=proj.manifest.source_revision,
        scope=proj.manifest.scope,
        source_node_id=alice.node_id,
    )

    fused = router.route_and_fuse(req, proj)
    assert len(fused.raw_engine_outputs) == 2
    assert all(isinstance(r, EngineOutputRecord) for r in fused.raw_engine_outputs)
    assert len(fused.candidates) == 1
    top = fused.candidates[0]
    assert 0.0 < top.fused_confidence <= 1.0
    assert len(top.supporting_engines) == 2
    assert top.evidence_count >= 2

    # Direct fuse_engine_results call preserves raw_engine_outputs
    direct = fuse_engine_results(request=req, projection=proj, raw_engine_outputs=fused.raw_engine_outputs)
    assert direct.raw_engine_outputs == fused.raw_engine_outputs
