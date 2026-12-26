# `unimemory.graph_intelligence.projection`

Read-only, disposable graph projection builders and atomic snapshot storage for Uni-GIF.

## Files

- [`__init__.py`](__init__.py) — Exports `GraphProjectionBuilder` and `GraphSnapshotStore`.
- [`builder.py`](builder.py) — `GraphProjectionBuilder` (`build_global`, project-scoped builds via a read-only `ProjectRegistry`). Materializes bounded `GraphProjection` artifacts without mutating source SQLite databases. Cross-project raw graph unions are deliberately unsupported.
- [`aggregate.py`](aggregate.py) — `ApprovedAggregateProjectionBuilder`. Builds aggregate projections strictly from sanitized `GlobalIntelligenceLayer` data after verifying independent UPIS and UniGov human-approval state.
- [`snapshot.py`](snapshot.py) — `GraphSnapshotStore`. Atomically publishes, loads, and prunes immutable `gif_<24-hex>` JSON snapshots separate from authoritative UniMemory databases.
