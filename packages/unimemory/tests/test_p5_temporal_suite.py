"""P5.1–P5.7 Temporal Graph Intelligence, Anti-Future-Leakage & Comparison Tests."""

from __future__ import annotations

import pytest

from unimemory.graph_intelligence.engines import EngineUnavailableError
from unimemory.graph_intelligence.temporal import (
    FutureLeakageError,
    GraphitiPatternAdapter,
    TGNTemporalAdapter,
    TemporalOrderingError,
    TemporalRuleReasoner,
    generate_temporal_dataset,
    reconstruct_historical_graph,
    run_temporal_comparison,
    validate_event_ordering,
    verify_no_future_leakage,
)


def test_temporal_event_ordering_and_validation() -> None:
    ds = generate_temporal_dataset(seed=11)
    validate_event_ordering(ds.events)
    assert len(ds.train_events) > 0
    assert len(ds.test_events) > 0

    # Out-of-order sequence must fail validation
    swapped = (ds.events[1], ds.events[0], *ds.events[2:])
    with pytest.raises(TemporalOrderingError, match="Non-monotonic"):
        validate_event_ordering(swapped)


def test_historical_reconstruction_and_future_leakage_rejection() -> None:
    ds = generate_temporal_dataset(seed=11)
    early_ts = ds.train_events[2].valid_from
    early_proj = reconstruct_historical_graph(ds, as_of_valid=early_ts, as_of_tx=early_ts)
    verify_no_future_leakage(early_proj, as_of_valid=early_ts, as_of_tx=early_ts)
    assert len(early_proj.edges) <= 3

    # Full cutoff projection must not pass an earlier as_of check
    full_proj = reconstruct_historical_graph(ds, as_of_valid=ds.cutoff_valid_at, as_of_tx=ds.cutoff_tx_at)
    assert len(full_proj.edges) > len(early_proj.edges)
    with pytest.raises(FutureLeakageError, match="Future valid_from leakage"):
        verify_no_future_leakage(full_proj, as_of_valid=early_ts, as_of_tx=early_ts)


def test_temporal_rule_reasoner_predictions_and_provenance() -> None:
    ds = generate_temporal_dataset(seed=11)
    hist_proj = reconstruct_historical_graph(ds, as_of_valid=ds.cutoff_valid_at, as_of_tx=ds.cutoff_tx_at)
    reasoner = TemporalRuleReasoner()
    src = ds.test_events[0].source_node_id
    candidates = [n.node_id for n in ds.nodes if n.node_id != src]

    preds = reasoner.predict_impacts(
        hist_proj,
        source_id=src,
        candidates=candidates,
        as_of=ds.cutoff_valid_at,
    )
    assert len(preds) == len(candidates)
    positive = [p for p in preds if p.score > 0.0]
    assert positive, "Expected at least one positive temporal rule prediction"
    assert positive[0].rule_id == "rule:depends_on_then_calls->impacts"
    assert len(positive[0].evidence) >= 2


def test_tgn_and_graphiti_honest_unavailable_and_comparison() -> None:
    ds = generate_temporal_dataset(seed=11)
    hist_proj = reconstruct_historical_graph(ds, as_of_valid=ds.cutoff_valid_at, as_of_tx=ds.cutoff_tx_at)

    tgn_probe = TGNTemporalAdapter.probe_runtime()
    if not tgn_probe.available:
        assert tgn_probe.error_code == "ENGINE_UNAVAILABLE"
        with pytest.raises(EngineUnavailableError, match="ENGINE_UNAVAILABLE"):
            TGNTemporalAdapter().rank_candidates(
                hist_proj,
                ds.nodes[0].node_id,
                [ds.nodes[1].node_id],
                as_of=ds.cutoff_valid_at,
            )

    summary = GraphitiPatternAdapter().summarize_bitemporal_patterns(hist_proj)
    assert summary["total_edges"] == len(hist_proj.edges)

    report = run_temporal_comparison(seeds=(11, 22, 33), k=5)
    assert report.leakage_checks_passed is True
    assert report.best_mrr > 0.0
    names = {r.model_name for r in report.results}
    assert {"TemporalRuleReasoner", "RecencyBaseline", TGNTemporalAdapter.ENGINE_ID, GraphitiPatternAdapter.ENGINE_ID}.issubset(names)
