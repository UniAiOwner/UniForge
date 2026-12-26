"""P4.3–P4.9 Benchmark Dataset Anti-Leakage, Baselines, Optional ML Adapters & Adoption Gate Tests."""

from __future__ import annotations

import pytest

from unimemory.graph_intelligence.benchmarks.p4_baselines import (
    AdamicAdarBaseline,
    CommonNeighborsBaseline,
    GraphFeatureLogisticBaseline,
    PPRBaseline,
    ResourceAllocationBaseline,
)
from unimemory.graph_intelligence.benchmarks.p4_comparison import (
    AdoptionVerdict,
    CandidateBenchmarkSummary,
    evaluate_adoption_gate,
    run_p4_multi_seed_comparison,
)
from unimemory.graph_intelligence.benchmarks.p4_dataset import (
    generate_p4_benchmark_dataset,
    verify_anti_leakage,
)
from unimemory.graph_intelligence.engines import (
    EngineTaskKind,
    EngineUnavailableError,
    IntelligenceRequest,
    NeoGFMAdapter,
    PyKEENAdapter,
)


def test_p4_dataset_temporal_and_entity_holdout_anti_leakage() -> None:
    ds = generate_p4_benchmark_dataset(seed=11)
    verify_anti_leakage(ds)
    assert len(ds.heldout_entities) >= 1
    assert len(ds.train_edges) > 0
    assert len(ds.validation_edges) > 0
    assert len(ds.test_edges) > 0

    train_pairs = {(e.source_node_id, e.target_node_id) for e in ds.train_projection.edges}
    for test_edge in ds.test_edges:
        assert test_edge.timestamp > ds.val_cutoff_ts
        assert (test_edge.source_node_id, test_edge.target_node_id) not in train_pairs

    # Injecting a test edge timestamp before cutoff must fail verification
    bad_test = ds.test_edges[0].model_copy(update={"timestamp": ds.train_cutoff_ts})
    corrupted = ds.model_copy(update={"test_edges": (bad_test, *ds.test_edges[1:])})
    with pytest.raises(AssertionError, match="temporal holdout"):
        verify_anti_leakage(corrupted)


def test_p4_all_five_deterministic_baselines_rank_candidates() -> None:
    ds = generate_p4_benchmark_dataset(seed=11)
    proj = ds.train_projection
    src = ds.test_edges[0].source_node_id
    candidates = [nid for nid in ds.all_node_ids if nid != src][:8]

    logistic = GraphFeatureLogisticBaseline(seed=11)
    logistic.fit(proj, ds.train_edges)

    for baseline in (
        CommonNeighborsBaseline(),
        AdamicAdarBaseline(),
        ResourceAllocationBaseline(),
        PPRBaseline(),
        logistic,
    ):
        ranked = baseline.rank_candidates(proj, src, candidates)
        assert len(ranked) == len(candidates)
        assert [cid for cid, _ in ranked]
        # Scores must be sorted descending
        scores = [sc for _, sc in ranked]
        assert scores == sorted(scores, reverse=True)


def test_optional_pykeen_and_neogfm_report_honest_unavailable() -> None:
    ds = generate_p4_benchmark_dataset(seed=11)
    req = IntelligenceRequest(
        request_id="req-ml-probe",
        task=EngineTaskKind.LINK_PREDICTION,
        snapshot_id=ds.train_projection.manifest.snapshot_id,
        source_revision=ds.train_projection.manifest.source_revision,
        scope=ds.scope,
        source_node_id=ds.all_node_ids[0],
    )

    for adapter_cls in (PyKEENAdapter, NeoGFMAdapter):
        probe = adapter_cls.probe_runtime()
        if not probe.available:
            assert probe.error_code == "ENGINE_UNAVAILABLE"
            with pytest.raises(EngineUnavailableError, match="ENGINE_UNAVAILABLE"):
                adapter_cls().predict(req, ds.train_projection)


def test_p4_multi_seed_comparison_and_formal_reject_gate() -> None:
    underperforming_ml = CandidateBenchmarkSummary(
        model_name="SyntheticWeakML",
        available=True,
        seeds_evaluated=(11, 22, 33),
        mean_mrr=0.05,
        mean_hits_at_k=0.1,
        mean_precision_at_k=0.05,
        mean_auprc=0.1,
        p50_latency_ms=12.0,
        p95_latency_ms=20.0,
        peak_ram_mb=256.0,
    )
    report = run_p4_multi_seed_comparison(
        seeds=(11, 22, 33),
        k=5,
        extra_candidates=(underperforming_ml,),
    )
    assert report.best_deterministic_mrr > 0.0
    names = {r.model_name for r in report.results}
    assert {
        "CommonNeighbors",
        "AdamicAdar",
        "ResourceAllocation",
        "PPR",
        "GraphFeatureLogisticBaseline",
        PyKEENAdapter.ENGINE_ID,
        NeoGFMAdapter.ENGINE_ID,
    }.issubset(names)

    weak_decision = next(d for d in report.decisions if d.candidate_name == "SyntheticWeakML")
    assert weak_decision.verdict == AdoptionVerdict.REJECT
    assert weak_decision.mrr_delta < 0.0

    for ml_id in (PyKEENAdapter.ENGINE_ID, NeoGFMAdapter.ENGINE_ID):
        probe = PyKEENAdapter.probe_runtime() if ml_id == PyKEENAdapter.ENGINE_ID else NeoGFMAdapter.probe_runtime()
        if not probe.available:
            dec = next(d for d in report.decisions if d.candidate_name == ml_id)
            assert dec.verdict == AdoptionVerdict.REJECT

    strong_decision = evaluate_adoption_gate(
        CandidateBenchmarkSummary(model_name="StrongCandidate", available=True, mean_mrr=0.99),
        best_baseline_name=report.best_deterministic_baseline,
        best_baseline_mrr=report.best_deterministic_mrr,
    )
    assert strong_decision.verdict == AdoptionVerdict.ADOPT
