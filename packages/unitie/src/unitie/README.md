# `packages/unitie/src/unitie` — UniTIE Core Modules

| Module | Phase | Purpose & Exports |
| :--- | :--- | :--- |
| [`contracts.py`](contracts.py) | `UF-TIE-01` | 12 canonical Pydantic schemas + 3 read-only `Protocol` ports |
| [`redaction.py`](redaction.py) | `UF-TIE-02` | `scrub_sensitive_text`, `hash_author_identity` |
| [`ledger.py`](ledger.py) | `UF-TIE-02` | `TemporalEvidenceLedger` (`.uniforge/unitie.db` WAL, `reconstruct_snapshot`) |
| [`history.py`](history.py) | `UF-TIE-02` | `ingest_git_history`, `HistoryIngestReport` (`-M` rename lineage + watermark) |
| [`current_state.py`](current_state.py) | `UF-TIE-03` | `build_current_system_model` (cross-domain scan + doc-vs-code drift) |
| [`evolution.py`](evolution.py) | `UF-TIE-04` | `analyze_evolution_signals`, `propose_causal_hypotheses` |
| [`forecasting.py`](forecasting.py) | `UF-TIE-05` | `forecast_metric_with_baseline`, `evaluate_forecast_outcome` |
| [`simulation.py`](simulation.py) | `UF-TIE-06` | `simulate_scenario` (non-mutating dependency & sandbox simulation) |
| [`direction.py`](direction.py) | `UF-TIE-07` | `recommend_direction` (multi-objective, human-approval gated) |
| [`cli.py`](cli.py) | `UF-TIE-08` | Typer CLI (`unitie past`, `present`, `future`, `recommend`) |

- Package root: [`../../README.md`](../../README.md)
- ADR specification: [`PLANNING/unitie/UF_TIE_01_ADR_AND_CONTRACTS.md`](../../../../PLANNING/unitie/UF_TIE_01_ADR_AND_CONTRACTS.md)
