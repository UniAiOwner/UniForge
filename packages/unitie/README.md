# `packages/unitie` — UniTIE (Temporal Intelligence & Software Evolution, Pillar #11)

**Status:** Canonical Pillar #11 (`version 2026.2.0`, module `unitie`, CLI `unitie` / `uniforge tie`). Promoted from `research/unitie/` after passing `UF-TIE-00`..`UF-TIE-08` Rule-of-Three proofs (`Workflow A` + `Workflow B`) and all 7 [`PILLAR_QUALIFICATION_GATES.md`](../../PLANNING/PILLAR_QUALIFICATION_GATES.md) requirements.

## Architecture & Capabilities

Answers the four connected lifecycle questions over derived `.uniforge/unitie.db` storage (never mutating frozen `UPIS v1.0` or `UniGov` tables):
1. **What was it?** (`history.py`, `ledger.py`, `redaction.py`) — Incremental Git ingestion (`git diff-tree -M` rename lineage), shallow-repo `partial_history` detection, full 64-char SHA-256 `ArtifactRef`, secret/PII scrubbing, and zero-future-leakage `reconstruct_snapshot`.
2. **What is it?** (`current_state.py`) — Cross-domain `build_current_system_model` (`code`, `test`, `doc`, `ui`, `schema_api`) with Python AST signatures and `DOC_PATH_MISSING` drift detection.
3. **What could it become?** (`evolution.py`, `forecasting.py`, `simulation.py`) — Churn/hotspot `EvolutionSignal`s, falsifiable `CausalHypothesis` records, persistence-baseline EMA forecasts (`MAE`, `Brier`, `80%` residual interval, concept-drift invalidation), and non-mutating what-if propagation (`mutated_production_state=False`).
4. **What should it become?** (`direction.py`, `cli.py`) — Multi-objective `EngineeringRecommendation` with mandatory `requires_human_approval=True` and standalone `unitie past|present|future|recommend` CLI.

## Source & Sub-Modules

- [`src/unitie/README.md`](src/unitie/README.md) — Core package modules & symbols.

## Honest Boundaries

- `packages/unitie/src/` has **zero** `uniforge` imports and **zero** cross-pillar direct imports (integrations use typed `Protocol` ports).
- Forecasts are empirical statistical baselines (`ema-quantile-v1`), never formal proofs; missing domains are reported explicitly.

## Verification

```bash
pytest -q packages/unitie/tests
ruff check packages/unitie/
```
