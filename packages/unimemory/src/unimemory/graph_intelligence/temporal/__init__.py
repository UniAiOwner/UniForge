"""P5 Temporal Graph Intelligence: Dataset, Historical Reconstruction & Rule Reasoning."""

from unimemory.graph_intelligence.temporal.adapters import (
    GraphitiPatternAdapter,
    TGNTemporalAdapter,
)
from unimemory.graph_intelligence.temporal.comparison import (
    TemporalComparisonReport,
    TemporalModelSummary,
    run_temporal_comparison,
)
from unimemory.graph_intelligence.temporal.dataset import (
    FutureLeakageError,
    TemporalDataset,
    TemporalEvent,
    TemporalOrderingError,
    generate_temporal_dataset,
    reconstruct_historical_graph,
    validate_event_ordering,
    verify_no_future_leakage,
)
from unimemory.graph_intelligence.temporal.rule_reasoner import (
    RecencyBaseline,
    TemporalPrediction,
    TemporalRuleReasoner,
)

__all__ = [
    "FutureLeakageError",
    "GraphitiPatternAdapter",
    "RecencyBaseline",
    "TGNTemporalAdapter",
    "TemporalComparisonReport",
    "TemporalDataset",
    "TemporalEvent",
    "TemporalModelSummary",
    "TemporalOrderingError",
    "TemporalPrediction",
    "TemporalRuleReasoner",
    "generate_temporal_dataset",
    "reconstruct_historical_graph",
    "run_temporal_comparison",
    "validate_event_ordering",
    "verify_no_future_leakage",
]
