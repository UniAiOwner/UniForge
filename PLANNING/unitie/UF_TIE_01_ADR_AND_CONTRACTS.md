# ADR-001 (`UF-TIE-01` / `M2-ARCH-01`): UniTIE Incubation, Temporal Contracts & Data Governance

- **Status:** `ACCEPTED_FOR_INCUBATION` (Not yet promoted to `packages/unitie/`)
- **Date:** 2026-12-20
- **Depends On:** [`UF_TIE_00_AUDIT_REPORT.md`](UF_TIE_00_AUDIT_REPORT.md), [`PILLAR_QUALIFICATION_GATES.md`](../PILLAR_QUALIFICATION_GATES.md)
- **Promotion Gate:** Deferred until `M3-PROOF-00` (`Workflow A` + `Workflow B`) passes Rule-of-Three.

---

## 1. Decision 1 — Isolated Incubation Location (`research/unitie/`)

- **Context:** `PILLAR_QUALIFICATION_GATES.md` prohibits premature `packages/unitie/` promotion AND prohibits adding new domain engines into `src/uniforge/`.
- **Decision:** All `UF-TIE-01` through `UF-TIE-07` prototypes live strictly inside **`research/unitie/`** (`pyproject.toml`, `README.md`, `src/unitie/`, `tests/`), isolated from `packages/*` and `src/uniforge/`.
- **Constraint:** `research/unitie/src/unitie/` MUST NEVER import from `uniforge` and may directly depend on at most **4 Tier-0 packages** (`unimemory`, `unibus`, `univerify`, `ui_designer`). Higher-tier pillars (`unigov`, `uniwatch`, `unireview`, `uniexec`, `councils`) integrate exclusively via typed `Protocol` ports injected at composition time and versioned `UniBus` events.

---

## 2. Decision 2 — Bi-Temporal Semantics & `ArtifactRef` Identity

Three orthogonal timestamps are preserved on temporal records (never collapsed):
- `event_time`: When the underlying change/event actually occurred (e.g., Git author/commit timestamp).
- `valid_from` / `valid_to`: Validity window of the derived assertion/state.
- `tx_from` / `tx_to`: Transaction/ingestion time when UniTIE observed or superseded the record.

Every tracked entity uses canonical **`ArtifactRef`** with:
- `artifact_id`, `artifact_kind` (`code`, `module`, `api`, `schema`, `ui_token`, `ui_screen`, `doc`, `test`, `infra`), `project_scope`,
- **`sha256`**: Full 64-character lowercase hex digest (never truncated 16-char prefixes),
- **`renamed_from` / `supersedes`**: Explicit lineage populated from `git log --follow` + AST symbol signatures + `UiDesigner` component IDs so file moves do not reset history.

---

## 3. Decision 3 — Derived Store, Secret Scrubbing & Retention (`.uniforge/unitie.db`)

- **Strict Ownership:** UniTIE NEVER writes into frozen `UPIS v1.0` tables or `UniGov` `state.db`. Derived state lives in `.uniforge/unitie.db` (SQLite WAL).
- **Content-Addressed Deduplication & Watermark:** Snapshots store SHA-256 content hashes + structural deltas with `last_indexed_commit_sha` watermark.
- **Ingestion Hygiene:** Historical diffs/logs pass secret & PII redaction before persistence, with bounded retention/compaction.
- **Anti-Forecast-Theatre Rule:** `Forecast` and `ForecastOutcome` enforce naive-baseline comparison, minimum sample-size checks, explicit `uncertainty_interval` (`Brier`, `MAE`, `coverage_80`), and `zero` future leakage.

---

## 4. Decision 4 — Canonical Contract Set (`research/unitie/src/unitie/contracts.py`)

Implemented and unit-tested Pydantic contracts:
`ArtifactRef`, `EvidenceRef`, `TemporalEdge`, `TemporalSystemSnapshot`, `CurrentSystemModel`, `EvolutionSignal`, `CausalHypothesis`, `Forecast`, `ScenarioSpec`, `ScenarioResult`, `EngineeringRecommendation`, `ForecastOutcome`, plus read-only `Protocol` ports (`MemoryReadPort`, `GovernanceReadPort`, `SandboxExecPort`).
