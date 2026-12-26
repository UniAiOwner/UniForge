"""P4.4 Pure-Python Deterministic & Logistic Link Prediction Baselines."""

from __future__ import annotations

import math
import random
from collections import defaultdict
from collections.abc import Sequence

from unimemory.graph_intelligence.benchmarks.p4_dataset import BenchmarkEdgeSample
from unimemory.graph_intelligence.contracts import GraphProjection


def _build_adjacency(projection: GraphProjection) -> dict[str, set[str]]:
    adj: dict[str, set[str]] = defaultdict(set)
    for edge in projection.edges:
        if edge.source_node_id == edge.target_node_id:
            continue
        adj[edge.source_node_id].add(edge.target_node_id)
        adj[edge.target_node_id].add(edge.source_node_id)
    return adj


def _ppr_scores(adj: dict[str, set[str]], source: str, *, alpha: float = 0.15, iterations: int = 20) -> dict[str, float]:
    if source not in adj:
        return {}
    scores: dict[str, float] = {source: 1.0}
    for _ in range(iterations):
        nxt: dict[str, float] = defaultdict(float)
        nxt[source] += alpha
        for u, val in scores.items():
            nbrs = adj.get(u)
            if not nbrs:
                nxt[source] += (1.0 - alpha) * val
                continue
            share = (1.0 - alpha) * val / float(len(nbrs))
            for v in nbrs:
                nxt[v] += share
        scores = dict(nxt)
    return scores


def _pair_features(adj: dict[str, set[str]], u: str, v: str, ppr_u: dict[str, float]) -> tuple[float, ...]:
    nu = adj.get(u, set())
    nv = adj.get(v, set())
    common = nu & nv
    cn = float(len(common))
    aa = sum(1.0 / math.log(len(adj[w])) if len(adj[w]) > 1 else 1.0 for w in common)
    ra = sum(1.0 / float(len(adj[w])) for w in common if len(adj[w]) > 0)
    ppr = ppr_u.get(v, 0.0)
    deg_u = math.log1p(len(nu))
    deg_v = math.log1p(len(nv))
    return (cn, aa, ra, ppr, deg_u, deg_v)


class CommonNeighborsBaseline:
    name = "CommonNeighbors"

    def rank_candidates(self, projection: GraphProjection, source_id: str, candidates: Sequence[str]) -> list[tuple[str, float]]:
        adj = _build_adjacency(projection)
        nu = adj.get(source_id, set())
        scored = [(c, float(len(nu & adj.get(c, set())))) for c in candidates]
        scored.sort(key=lambda x: (-x[1], x[0]))
        return scored


class AdamicAdarBaseline:
    name = "AdamicAdar"

    def rank_candidates(self, projection: GraphProjection, source_id: str, candidates: Sequence[str]) -> list[tuple[str, float]]:
        adj = _build_adjacency(projection)
        nu = adj.get(source_id, set())
        scored: list[tuple[str, float]] = []
        for c in candidates:
            common = nu & adj.get(c, set())
            score = sum(1.0 / math.log(len(adj[w])) if len(adj[w]) > 1 else 1.0 for w in common)
            scored.append((c, score))
        scored.sort(key=lambda x: (-x[1], x[0]))
        return scored


class ResourceAllocationBaseline:
    name = "ResourceAllocation"

    def rank_candidates(self, projection: GraphProjection, source_id: str, candidates: Sequence[str]) -> list[tuple[str, float]]:
        adj = _build_adjacency(projection)
        nu = adj.get(source_id, set())
        scored: list[tuple[str, float]] = []
        for c in candidates:
            common = nu & adj.get(c, set())
            score = sum(1.0 / float(len(adj[w])) for w in common if len(adj[w]) > 0)
            scored.append((c, score))
        scored.sort(key=lambda x: (-x[1], x[0]))
        return scored


class PPRBaseline:
    name = "PPR"

    def rank_candidates(self, projection: GraphProjection, source_id: str, candidates: Sequence[str]) -> list[tuple[str, float]]:
        adj = _build_adjacency(projection)
        ppr = _ppr_scores(adj, source_id)
        scored = [(c, ppr.get(c, 0.0)) for c in candidates]
        scored.sort(key=lambda x: (-x[1], x[0]))
        return scored


class GraphFeatureLogisticBaseline:
    """Pure-Python L2-regularized logistic regression over topological graph features."""

    name = "GraphFeatureLogisticBaseline"

    def __init__(self, *, seed: int = 11, epochs: int = 40, lr: float = 0.15, l2: float = 1e-3) -> None:
        self.seed = seed
        self.epochs = epochs
        self.lr = lr
        self.l2 = l2
        self._weights: list[float] = [0.0] * 6
        self._bias: float = 0.0

    @staticmethod
    def _sigmoid(z: float) -> float:
        if z >= 0:
            return 1.0 / (1.0 + math.exp(-min(z, 30.0)))
        ez = math.exp(max(z, -30.0))
        return ez / (1.0 + ez)

    def fit(self, projection: GraphProjection, train_edges: Sequence[BenchmarkEdgeSample]) -> None:
        adj = _build_adjacency(projection)
        node_ids = [n.node_id for n in projection.nodes]
        pos_pairs = {(e.source_node_id, e.target_node_id) for e in train_edges}
        rng = random.Random(self.seed)

        ppr_cache: dict[str, dict[str, float]] = {}
        examples: list[tuple[tuple[float, ...], float]] = []
        for e in train_edges:
            if e.source_node_id not in ppr_cache:
                ppr_cache[e.source_node_id] = _ppr_scores(adj, e.source_node_id)
            examples.append((_pair_features(adj, e.source_node_id, e.target_node_id, ppr_cache[e.source_node_id]), 1.0))
            for _ in range(2):
                neg = rng.choice(node_ids)
                if neg != e.source_node_id and (e.source_node_id, neg) not in pos_pairs and (neg, e.source_node_id) not in pos_pairs:
                    examples.append((_pair_features(adj, e.source_node_id, neg, ppr_cache[e.source_node_id]), 0.0))

        weights = [0.0] * 6
        bias = 0.0
        for _ in range(self.epochs):
            rng.shuffle(examples)
            for feats, label in examples:
                z = bias + sum(w * x for w, x in zip(weights, feats, strict=True))
                pred = self._sigmoid(z)
                err = pred - label
                bias -= self.lr * err
                for i in range(6):
                    weights[i] -= self.lr * (err * feats[i] + self.l2 * weights[i])
        self._weights = weights
        self._bias = bias

    def rank_candidates(self, projection: GraphProjection, source_id: str, candidates: Sequence[str]) -> list[tuple[str, float]]:
        adj = _build_adjacency(projection)
        ppr_u = _ppr_scores(adj, source_id)
        scored: list[tuple[str, float]] = []
        for c in candidates:
            feats = _pair_features(adj, source_id, c, ppr_u)
            z = self._bias + sum(w * x for w, x in zip(self._weights, feats, strict=True))
            scored.append((c, self._sigmoid(z)))
        scored.sort(key=lambda x: (-x[1], x[0]))
        return scored
