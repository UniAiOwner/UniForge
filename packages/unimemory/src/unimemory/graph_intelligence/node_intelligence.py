"""P6 Part A: Node Intelligence (Deterministic Neighborhood Baseline & Optional GraphPFN Adapter)."""

from __future__ import annotations

import importlib.util
import math
import time
import tracemalloc
from collections import Counter, defaultdict

from pydantic import Field

from unimemory.graph_intelligence.contracts import (
    ContractModel,
    EvidenceReference,
    GraphProjection,
    ProjectionScope,
)


class EngineUnavailableError(RuntimeError):
    """Raised when an optional ML runtime (e.g. GraphPFN/torch) is not installed."""


class NodeTaskSample(ContractModel):
    node_id: str = Field(min_length=1)
    true_label: str = Field(min_length=1)
    true_numeric_target: float = Field(ge=0.0)
    split: str = Field(pattern=r"^(train|test)$")


class NodeTaskDataset(ContractModel):
    dataset_id: str = Field(min_length=1)
    scope: ProjectionScope
    projection: GraphProjection
    samples: tuple[NodeTaskSample, ...] = Field(min_length=1)


class NodePrediction(ContractModel):
    node_id: str = Field(min_length=1)
    predicted_label: str = Field(min_length=1)
    predicted_numeric: float = Field(ge=0.0)
    confidence: float = Field(ge=0.0, le=1.0)
    evidence: tuple[EvidenceReference, ...] = ()


class NodeScorecard(ContractModel):
    """Dedicated node-task scorecard (strictly separate from Link and Document scorecards)."""

    scorecard_kind: str = "NODE_INTELLIGENCE"
    engine_id: str = Field(min_length=1)
    macro_f1: float = Field(ge=0.0, le=1.0)
    accuracy: float = Field(ge=0.0, le=1.0)
    mae: float = Field(ge=0.0)
    rmse: float = Field(ge=0.0)
    p50_latency_ms: float = Field(ge=0.0)
    peak_ram_mb: float = Field(ge=0.0)
    sample_count: int = Field(ge=1)


class NeighborhoodNodeBaseline:
    """Deterministic degree + neighbor-majority node classifier & authority/degree regressor."""

    engine_id = "unimemory-node-neighborhood-v1"

    def evaluate(self, dataset: NodeTaskDataset) -> tuple[list[NodePrediction], NodeScorecard]:
        tracemalloc.start()
        t0 = time.perf_counter()

        adj: dict[str, set[str]] = defaultdict(set)
        edge_conf: dict[str, list[float]] = defaultdict(list)
        node_map = {n.node_id: n for n in dataset.projection.nodes}
        for edge in dataset.projection.edges:
            adj[edge.source_node_id].add(edge.target_node_id)
            adj[edge.target_node_id].add(edge.source_node_id)
            edge_conf[edge.source_node_id].append(edge.confidence)
            edge_conf[edge.target_node_id].append(edge.confidence)

        train_labels = {s.node_id: s.true_label for s in dataset.samples if s.split == "train"}
        train_nums = {s.node_id: s.true_numeric_target for s in dataset.samples if s.split == "train"}
        global_majority = Counter(train_labels.values()).most_common(1)[0][0] if train_labels else "UNKNOWN"
        global_mean_num = (
            sum(train_nums.values()) / float(len(train_nums)) if train_nums else 0.0
        )

        test_samples = [s for s in dataset.samples if s.split == "test"] or list(dataset.samples)
        preds: list[NodePrediction] = []
        latencies: list[float] = []

        for sample in test_samples:
            st = time.perf_counter()
            nbrs = sorted(adj.get(sample.node_id, ()))
            nbr_labels = [train_labels[n] for n in nbrs if n in train_labels]
            if nbr_labels:
                counts = Counter(nbr_labels)
                pred_label, top_count = counts.most_common(1)[0]
                conf = round(top_count / float(len(nbr_labels)), 6)
            else:
                pred_label = global_majority
                conf = 0.5

            nbr_nums = [train_nums[n] for n in nbrs if n in train_nums]
            if nbr_nums:
                pred_num = sum(nbr_nums) / float(len(nbr_nums))
            else:
                deg = float(len(nbrs))
                confs = edge_conf.get(sample.node_id, ())
                avg_c = (sum(confs) / float(len(confs))) if confs else 0.0
                pred_num = deg * avg_c if deg > 0 else global_mean_num

            node_obj = node_map.get(sample.node_id)
            evs = node_obj.evidence if node_obj is not None else ()
            preds.append(
                NodePrediction(
                    node_id=sample.node_id,
                    predicted_label=pred_label,
                    predicted_numeric=round(max(0.0, pred_num), 6),
                    confidence=conf,
                    evidence=evs,
                )
            )
            latencies.append((time.perf_counter() - st) * 1000.0)

        _, peak_bytes = tracemalloc.get_traced_memory()
        tracemalloc.stop()

        # Compute macro_f1, accuracy, mae, rmse
        correct = sum(1 for s, p in zip(test_samples, preds, strict=True) if s.true_label == p.predicted_label)
        accuracy = correct / float(len(test_samples))
        labels = sorted({s.true_label for s in test_samples} | {p.predicted_label for p in preds})
        f1s: list[float] = []
        for lbl in labels:
            tp = sum(1 for s, p in zip(test_samples, preds, strict=True) if s.true_label == lbl and p.predicted_label == lbl)
            fp = sum(1 for s, p in zip(test_samples, preds, strict=True) if s.true_label != lbl and p.predicted_label == lbl)
            fn = sum(1 for s, p in zip(test_samples, preds, strict=True) if s.true_label == lbl and p.predicted_label != lbl)
            denom = (2 * tp) + fp + fn
            f1s.append((2.0 * tp) / float(denom) if denom > 0 else 0.0)
        macro_f1 = sum(f1s) / float(len(f1s)) if f1s else 0.0

        abs_errs = [abs(s.true_numeric_target - p.predicted_numeric) for s, p in zip(test_samples, preds, strict=True)]
        sq_errs = [(s.true_numeric_target - p.predicted_numeric) ** 2 for s, p in zip(test_samples, preds, strict=True)]
        mae = sum(abs_errs) / float(len(abs_errs))
        rmse = math.sqrt(sum(sq_errs) / float(len(sq_errs)))

        lat_sorted = sorted(latencies)
        p50 = lat_sorted[len(lat_sorted) // 2] if lat_sorted else round((time.perf_counter() - t0) * 1000.0, 4)

        scorecard = NodeScorecard(
            engine_id=self.engine_id,
            macro_f1=round(macro_f1, 6),
            accuracy=round(accuracy, 6),
            mae=round(mae, 6),
            rmse=round(rmse, 6),
            p50_latency_ms=round(p50, 4),
            peak_ram_mb=round(peak_bytes / (1024.0 * 1024.0), 4),
            sample_count=len(test_samples),
        )
        return preds, scorecard


class GraphPFNAdapter:
    """Optional GraphPFN / TabPFN adapter (never fakes ML results when unprovisioned)."""

    engine_id = "unimemory-graphpfn-optional"

    @classmethod
    def is_available(cls) -> bool:
        has_torch = importlib.util.find_spec("torch") is not None
        has_pfn = (
            importlib.util.find_spec("graphpfn") is not None
            or importlib.util.find_spec("tabpfn") is not None
        )
        return has_torch and has_pfn

    def probe(self) -> dict[str, object]:
        avail = self.is_available()
        return {
            "engine_id": self.engine_id,
            "available": avail,
            "status": "READY" if avail else "ENGINE_UNAVAILABLE",
        }

    def evaluate(self, dataset: NodeTaskDataset) -> tuple[list[NodePrediction], NodeScorecard]:
        if not self.is_available():
            raise EngineUnavailableError(
                "ENGINE_UNAVAILABLE: GraphPFN/TabPFN + torch runtime is not installed."
            )
        raise EngineUnavailableError(
            "ENGINE_UNAVAILABLE: GraphPFN checkpoint not configured for offline execution."
        )
