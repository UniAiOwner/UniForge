# Provenance-Gated UniMemory Sync Contract (`WS-09`)

- **Interface (`intelligence/design_learning.py`):** `DesignKnowledgeSink` Protocol (`stage_pattern`, `promote_pattern`) + `InMemoryKnowledgeSink`.
- **State Machine:** `LOCAL_ONLY` -> `PENDING_APPROVAL` -> `SYNCED` | `REJECTED` | `SYNC_FAILED`.
- **Invariants:** Rejects `T0_UNTRUSTED` / `T1_QUARANTINED` staging, idempotent by `deduplication_key`, preserves local JSON store on `SYNC_FAILED`, zero direct `packages/unimemory` imports (full adapter deferred to P6).
