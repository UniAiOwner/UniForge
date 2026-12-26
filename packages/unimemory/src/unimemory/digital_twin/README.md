# `unimemory.digital_twin`

Derived Project Digital Twin entity model and deterministic repository scanner/reconciler for **UniForge 3.0** (`UF-3.0-P1` / `U1`).

## Modules

- [`models.py`](./models.py): Canonical entity/edge dataclasses (`EntityType` across 20 domain types, `RelationType`, `FreshnessState`, `DigitalTwinEntity`, `DigitalTwinEdge`, `DigitalTwinSnapshot`) with `UNKNOWN` fail-closed semantics.
- [`scanner.py`](./scanner.py): Deterministic SHA-256 repository scanner, deleted-file detector, incremental reconciler, stale-marker helper, and `.og` compatibility bridge.

## Authority Boundary

The Project Digital Twin is a read-only derived snapshot of canonical repository sources. It never replaces the repository as an editable source of truth and never grants authorization or permissions.
