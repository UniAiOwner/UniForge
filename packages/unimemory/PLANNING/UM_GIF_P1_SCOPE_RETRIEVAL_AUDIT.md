# UM-GIF P1 — Scope-Aware Retrieval & Cache Isolation Audit

**Audit ID:** UM-GIF-P1-SCOPE-01  
**Version:** 1.0.0  
**Status:** INITIAL CACHE HARDENING IMPLEMENTED — API SCOPE CONTRACT STILL OPEN  
**Branch:** `feat/um-gif-01-repo-fit-readme`

---

## 1. Executive finding

UniMemory's primary project isolation boundary is physical: `ProjectRegistry` resolves each registered project to its own `intelligence.db`, while GlobalIntelligence uses a separate global database. `SemanticGraphManager` operates on the SQLite connection supplied to it (or the default memory database connection). This is a useful baseline, but the retrieval API does not carry an explicit typed project-scope object; its trust boundary is the connection supplied by the caller.

The most concrete defect found in this audit was the legacy neighborhood cache. Its key contained only seed entities and traversal bounds. It did not distinguish the database, database revision or caller mutation of the cached list. Reusing a manager across database contexts could therefore return a neighborhood computed from a different database; callers could also mutate the cached result.

The feature branch now partitions cache entries by database identity, main-file and WAL file fingerprints, SQLite `data_version`, connection-local `total_changes`, seed set and traversal bounds. Cached edge collections are immutable tuples and callers receive fresh lists.

## 2. Verified repository architecture

- `ProjectRegistry.get_project_db_path(project_id)` resolves a distinct project database path under the registry's projects directory.
- `ProjectRegistry.open_project_engine(project_id)` opens only the registered project's `intelligence.db`.
- `ProjectRegistry.get_global_intelligence()` opens the separate `global_intelligence.db` layer.
- `GraphProjectionBuilder.build_project(...)` resolves the explicit project ID through a read-only registry and reads the resolved database in SQLite read-only mode.
- `SemanticGraphManager` uses its bound connection when supplied; otherwise it opens the default UniMemory database connection. It does not itself validate a project ID or registry membership.

**Boundary statement:** physical database separation is the current scope authority. A caller that supplies an arbitrary SQLite connection can select an arbitrary database; the manager does not independently prove that the connection belongs to a particular registered project.

## 3. Findings

### F-01 — Neighborhood cache was not database/revision scoped (FIXED)

Old key: `(sorted_seed_entities, max_hops, max_edges)`.

The key did not distinguish different SQLite files or database revisions.

**Implemented fix:** cache identity now includes resolved main database path, device/inode, mtime/size, WAL identity/fingerprint, SQLite `data_version`, `total_changes`, seeds and traversal bounds. This supports both long-lived bound connections and default connection factories that open a new connection per query.

### F-02 — Cache returned a mutable shared list (FIXED)

A caller could mutate the list returned on a cache hit and poison subsequent retrievals.

**Implemented fix:** cache stores tuples; every retrieval returns a fresh list.

### F-03 — Current-only PPR and bitemporal typed retrieval are separate APIs (DOCUMENTED)

- `get_local_neighborhood` and `compute_hipporag_pagerank` use current facts only.
- `get_typed_local_neighborhood` supports `valid_at` and `tx_at`, preserves subject/predicate/object direction, confidence, provenance and authority.
- Do not describe legacy PPR as bitemporal retrieval. A separate temporal PPR contract would be required if that capability is needed.

### F-04 — Bounded typed neighborhood does not report truncation (OPEN)

`get_typed_local_neighborhood` stops at `max_edges` and returns the collected facts without an explicit completeness/truncation signal. A caller cannot distinguish a complete neighborhood from a bounded partial result based on the return value alone.

**Required fix:** introduce a result contract containing facts, scope/database identity, temporal selector, requested limits, returned counts, completeness status and truncation reason. Preserve the existing list API as a compatibility wrapper only.

### F-05 — Scope is implicit in generic manager construction (PARTIALLY FIXED)

Added `ProjectRegistry.open_project_semantic_manager(project_id)`, a context-managed factory that opens the registered project's own engine and yields a `SemanticGraphManager` pinned to the exact expected database path and project ID. The manager checks its bound path on every connection access and rejects a foreign connection. The result contract carries the optional project scope.

The generic `SemanticGraphManager(db_conn=...)` constructor remains available for low-level/test use and does not prove registry membership. Production project-scoped callers should use the registry factory. A full call-site migration and CI verification remain required.

### F-06 — Alias and cache invalidation semantics need further adversarial coverage (OPEN)

Alias mappings are stored in the same database, and explicit alias updates clear the local cache. Cache fingerprints now cover database writes, but tests should also cover alias replacement, database replacement, WAL checkpoint and manager lifecycle behavior under concurrent writes.

## 4. Implemented files

- `packages/unimemory/src/unimemory/semantic.py`
  - Cache key now includes database/WAL identity and revision signals.
  - Cached results stored as immutable tuples.
  - Return values copied to prevent caller mutation.
  - Added `NeighborhoodQueryResult` and `get_typed_local_neighborhood_result` with explicit completeness/truncation metadata.
  - Added optional project scope and expected DB-path binding to `SemanticGraphManager`.
- `packages/unimemory/tests/test_semantic_neighborhood_cache_isolation.py`
  - Two database identities with identical seed names remain isolated.
  - External writer commit invalidates cached neighborhood.
  - Mutating a returned list does not poison cached state.
  - Reopened default connections detect database/WAL revision changes.
- `packages/unimemory/tests/test_semantic_neighborhood_result.py`
  - Edge/hop truncation, complete/empty result and compatibility wrapper behavior.
- `packages/unimemory/src/unimemory/project_intelligence/registry.py`
  - Added `open_project_semantic_manager(project_id)` context manager; rejects registry path mismatch.
- `packages/unimemory/tests/test_semantic_neighborhood_cache_isolation.py`
  - Added a test proving the scoped manager rejects a foreign SQLite connection.

## 5. Required P1 execution sequence

| Step | Work | Exit condition |
|---|---|---|
| P1-A | Cache identity and mutation isolation | Cross-DB, cross-connection and mutation tests pass |
| P1-B | Explicit scope-bound retrieval API | ProjectRegistry is the only route to project-scoped manager creation |
| P1-C | Completeness-aware bounded neighborhood result | Truncation is explicit and cannot masquerade as complete |
| P1-D | Temporal and alias/cache adversarial tests | valid-time, transaction-time and alias changes are isolated |
| P1-E | Package + monorepo verification | Exact head passes package gates; integration failures tracked separately |

## 6. Safety invariants

- No raw project graph union.
- Project graph reads must resolve through a single registered project.
- Global aggregate reads remain a separate, consent- and approval-gated path.
- Retrieval limits must be visible to callers; incomplete results must never be represented as complete.
- PPR remains current-only until a separate bitemporal PPR contract and tests exist.

## 7. CI checkpoint

On commit `7cc49e95cf74526410e98964a347d300f81f68fa`, the UniMemory package critical Ruff gate passed and pytest reported **155 passed in 7.24s** (run `50384902841`). This includes database/WAL fingerprint, reopened-connection, typed-neighborhood truncation and completeness tests. The subsequent registry-bound manager factory and foreign-connection test were added after this run and require exact-head CI.

