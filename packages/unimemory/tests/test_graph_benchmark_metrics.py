from __future__ import annotations

import pytest

from unimemory.graph_intelligence.benchmarks.metrics import (
    auprc,
    hits_at_k,
    ndcg_at_k,
    precision_at_k,
    recall_at_k,
    reciprocal_rank,
)


def test_binary_ranking_metrics_match_hand_calculated_fixture() -> None:
    relevant = {"a", "c"}
    ranked = ("b", "a", "c")
    assert recall_at_k(relevant, ranked, 2) == pytest.approx(0.5)
    assert precision_at_k(relevant, ranked, 2) == pytest.approx(0.5)
    assert reciprocal_rank(relevant, ranked) == pytest.approx(0.5)
    assert hits_at_k(relevant, ranked, 2) == 1.0
    assert hits_at_k(relevant, ("x", "y"), 2) == 0.0


def test_precision_at_k_counts_missing_rank_slots_as_misses() -> None:
    assert precision_at_k({"a"}, ("a",), 5) == pytest.approx(0.2)


def test_ndcg_uses_graded_gain_and_ideal_order() -> None:
    score = ndcg_at_k({"a": 3, "b": 0, "c": 1}, ("a", "b", "c"), 3)
    ideal = 7.0 + 1.0 / 1.584962500721156
    assert score == pytest.approx(7.5 / ideal)


def test_auprc_matches_hand_calculated_ranking() -> None:
    assert auprc(
        {"a": 0.9, "b": 0.8, "c": 0.1},
        {"a": 1, "b": 0, "c": 1},
    ) == pytest.approx(5.0 / 6.0)


def test_auprc_treats_tied_scores_as_one_threshold_group() -> None:
    scores = {"a": 0.9, "b": 0.9, "c": 0.1}
    labels = {"a": 1, "b": 0, "c": 1}
    assert auprc(scores, labels) == pytest.approx(7.0 / 12.0)
    assert auprc(dict(reversed(tuple(scores.items()))), labels) == pytest.approx(7.0 / 12.0)


@pytest.mark.parametrize(
    ("function", "args"),
    [
        (recall_at_k, (set(), ("a",), 1)),
        (precision_at_k, ({"a"}, ("a", "a"), 2)),
        (hits_at_k, ({"a"}, ("a",), 0)),
        (reciprocal_rank, (set(), ("a",))),
    ],
)
def test_ranking_metrics_reject_ambiguous_inputs(function, args) -> None:
    with pytest.raises(ValueError):
        function(*args)


def test_ndcg_and_auprc_reject_missing_positive_labels() -> None:
    with pytest.raises(ValueError, match="positively relevant"):
        ndcg_at_k({"a": 0}, ("a",), 1)
    with pytest.raises(ValueError, match="positive label"):
        auprc({"a": 0.5}, {"a": 0})


def test_auprc_rejects_non_finite_scores_and_mismatched_ids() -> None:
    with pytest.raises(ValueError, match="finite"):
        auprc({"a": float("nan")}, {"a": 1})
    with pytest.raises(ValueError, match="same non-empty"):
        auprc({"a": 0.5}, {"b": 1})
