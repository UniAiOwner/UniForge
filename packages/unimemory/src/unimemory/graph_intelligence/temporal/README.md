# `unimemory.graph_intelligence.temporal`

P5 Temporal Graph Intelligence: ordered event datasets, future-leakage enforcement, historical graph reconstruction, deterministic temporal rule reasoning, and optional temporal adapters.

## Files

- [`__init__.py`](__init__.py) — Exports dataset, rule reasoner, adapters, and comparison utilities.
- [`dataset.py`](dataset.py) — `TemporalEvent`, `TemporalDataset`, `TemporalOrderingError`, `FutureLeakageError`, `generate_temporal_dataset`, `validate_event_ordering`, `verify_no_future_leakage`, `reconstruct_historical_graph`.
- [`rule_reasoner.py`](rule_reasoner.py) — `TemporalRuleReasoner` (TLogic-inspired), `RecencyBaseline` (exponential time-decay proximity), `TemporalPrediction`.
- [`adapters.py`](adapters.py) — `GraphitiPatternAdapter` and `TGNTemporalAdapter`.
- [`comparison.py`](comparison.py) — `run_temporal_comparison`, `TemporalComparisonReport`, `TemporalModelSummary`.

## Key Invariants

- **Strict Anti-Future-Leakage**: `validate_event_ordering` enforces monotonic event timestamps (`TemporalOrderingError`), and `verify_no_future_leakage` raises `FutureLeakageError` if any training/query view observes events past its `as_of` cutoff.
