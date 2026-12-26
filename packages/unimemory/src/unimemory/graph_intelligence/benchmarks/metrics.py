"""Task-level ranking and classification metrics for Uni-GIF benchmarks.

Metric functions are deterministic, dependency-free and reject ambiguous inputs.
They never read source stores or mutate benchmark artifacts.
"""

from __future__ import annotations

import math
from collections.abc import Collection, Mapping, Sequence


def _validate_k(k: int) -> None:
    if isinstance(k, bool) or k < 1:
        raise ValueError("k must be a positive integer")


def _validate_ranking(ranked_ids: Sequence[str]) -> tuple[str, ...]:
    ranked = tuple(ranked_ids)
    if any(not item.strip() for item in ranked):
        raise ValueError("ranked candidate IDs must be non-empty")
    if len(ranked) != len(set(ranked)):
        raise ValueError("ranked candidate IDs must be unique")
    return ranked


def _validate_relevance(relevance_by_candidate: Mapping[str, int]) -> None:
    if any(not key.strip() for key in relevance_by_candidate):
        raise ValueError("relevance candidate IDs must be non-empty")
    if any(
        not isinstance(value, int) or isinstance(value, bool) or value < 0
        for value in relevance_by_candidate.values()
    ):
        raise ValueError("relevance grades must be non-negative integers")


def recall_at_k(relevant_ids: Collection[str], ranked_ids: Sequence[str], k: int) -> float:
    """Fraction of all relevant candidates retrieved in the first k positions."""
    _validate_k(k)
    relevant = set(relevant_ids)
    if not relevant:
        raise ValueError("recall is undefined when the relevant set is empty")
    ranked = _validate_ranking(ranked_ids)
    return len(relevant.intersection(ranked[:k])) / len(relevant)


def precision_at_k(relevant_ids: Collection[str], ranked_ids: Sequence[str], k: int) -> float:
    """Fraction of the first k positions that are relevant; missing slots count as misses."""
    _validate_k(k)
    relevant = set(relevant_ids)
    if not relevant:
        raise ValueError("precision requires a non-empty relevant set")
    ranked = _validate_ranking(ranked_ids)
    return sum(item in relevant for item in ranked[:k]) / k


def reciprocal_rank(relevant_ids: Collection[str], ranked_ids: Sequence[str]) -> float:
    """Reciprocal rank of the first relevant candidate, or zero if none is retrieved."""
    relevant = set(relevant_ids)
    if not relevant:
        raise ValueError("reciprocal rank requires a non-empty relevant set")
    for rank, candidate_id in enumerate(_validate_ranking(ranked_ids), start=1):
        if candidate_id in relevant:
            return 1.0 / rank
    return 0.0


def hits_at_k(relevant_ids: Collection[str], ranked_ids: Sequence[str], k: int) -> float:
    """Return 1.0 if at least one relevant candidate occurs in the first k positions."""
    _validate_k(k)
    relevant = set(relevant_ids)
    if not relevant:
        raise ValueError("Hits@K requires a non-empty relevant set")
    ranked = _validate_ranking(ranked_ids)
    return float(any(item in relevant for item in ranked[:k]))


def ndcg_at_k(relevance_by_candidate: Mapping[str, int], ranked_ids: Sequence[str], k: int) -> float:
    """Normalized discounted cumulative gain with graded relevance (gain=2^grade-1)."""
    _validate_k(k)
    _validate_relevance(relevance_by_candidate)
    if not any(grade > 0 for grade in relevance_by_candidate.values()):
        raise ValueError("nDCG requires at least one positively relevant candidate")
    ranked = _validate_ranking(ranked_ids)

    def gain(grade: int, rank: int) -> float:
        return (2**grade - 1) / math.log2(rank + 1)

    dcg = sum(
        gain(relevance_by_candidate.get(candidate_id, 0), rank)
        for rank, candidate_id in enumerate(ranked[:k], start=1)
    )
    ideal_grades = sorted(relevance_by_candidate.values(), reverse=True)[:k]
    ideal_dcg = sum(gain(grade, rank) for rank, grade in enumerate(ideal_grades, start=1))
    return dcg / ideal_dcg if ideal_dcg else 0.0


def auprc(scores: Mapping[str, float], labels: Mapping[str, int]) -> float:
    """Non-interpolated area under the precision-recall curve.

    Equal-score candidates are processed as one threshold group, avoiding an
    arbitrary order-dependent advantage within ties.
    """
    if not scores or set(scores) != set(labels):
        raise ValueError("scores and labels must contain the same non-empty candidate IDs")
    if any(not key.strip() for key in scores):
        raise ValueError("candidate IDs must be non-empty")
    if any(not math.isfinite(score) for score in scores.values()):
        raise ValueError("candidate scores must be finite")
    if any(isinstance(label, bool) or label not in (0, 1) for label in labels.values()):
        raise ValueError("AUPRC labels must be binary integers (0 or 1)")

    positives = sum(labels.values())
    if positives == 0:
        raise ValueError("AUPRC requires at least one positive label")

    ordered = sorted(scores, key=lambda candidate_id: (-scores[candidate_id], candidate_id))
    true_positives = false_positives = 0
    previous_recall = 0.0
    area = 0.0
    index = 0
    while index < len(ordered):
        score = scores[ordered[index]]
        group_end = index
        while group_end < len(ordered) and scores[ordered[group_end]] == score:
            candidate_id = ordered[group_end]
            if labels[candidate_id] == 1:
                true_positives += 1
            else:
                false_positives += 1
            group_end += 1

        recall = true_positives / positives
        precision = true_positives / (true_positives + false_positives)
        area += (recall - previous_recall) * precision
        previous_recall = recall
        index = group_end

    return area
