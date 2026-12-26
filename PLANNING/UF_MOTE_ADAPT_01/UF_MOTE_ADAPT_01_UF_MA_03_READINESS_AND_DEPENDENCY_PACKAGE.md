# UF-MOTE-ADAPT-01 — UF-MA-03 Readiness & Dependency Package (Stage S3 Assessment)

**Status:** `ASSESSMENT_COMPLETE` (`UF-MA-03` remains **BLOCKED** in `.unigov/state.db`; zero UF-MA-03 code edits performed)  
**Target Workstream:** `UF-MA-03 — Durable Reflection Persistence (P1)`

---

## 1. Current State Observed in Repository

- `packages/unigov/src/unigov/reflexive_learner.py` defines `ErrorCategory`, `ErrorEpisode`, `CandidateInvariantRule`, and `ReflexiveLearner`.
- `ReflexiveLearner.__init__()` currently initializes `self.episodes: List[ErrorEpisode] = []` in RAM only (no durable SQLite/WAL reload across process restarts, no duplicate episode deduplication across restarts, and no concurrent write locking).
- `ReflexiveLearner` is already wired to submit candidate rules via WP-1/WP-2 proposals (from P2), but episode history itself is ephemeral in memory.

## 2. Dependency & Blocker Analysis

- **Upstream Blockers:** `UF-MA-03` should remain `BLOCKED` until `UF-MA-02` (`WP-3 P4–P8` + `WP-4`) is accepted, ensuring the governed learning proposal consumer contract is frozen before migrating `ReflexiveLearner` storage.
- **Backward Compatibility Constraint:** Existing in-memory attributes (`self.episodes`, `record_failure(...)`, `ErrorEpisode`, `CandidateInvariantRule`) must remain backward-compatible for existing callers and tests.

## 3. Proposed UF-MA-03 Implementation Scope (When Authorized)

1. **Durable SQLite WAL Persistence:** Persist `ErrorEpisode` and `CandidateInvariantRule` records into durable storage (`.unigov/state.db` additive schema or `storage_dir` SQLite WAL DB) with automatic reload on `ReflexiveLearner.__init__()`.
2. **Deduplication & Concurrency:** Content-hash idempotency for duplicate episodes, WAL + `busy_timeout=5000` for concurrent writers, and corrupt-record resilience.
3. **Adversarial & Restart Recovery Tests:** Verify process restart reload, duplicate suppression, concurrent writes, and backward compatibility with existing `unigov` tests.
