> **Historical baseline notice (2026-12-18):** This DAG spec records an earlier repository snapshot (`09a4fbe...`, 13 source files, 3 test files). It is retained for historical traceability and is **not the current execution baseline**. The repository-reconciled Uni-GIF audit and master plan supersede its inventory and next-step sequencing. Reconcile any still-useful requirements against the current source before execution. See [UM-GIF Repository Fit Audit](UM_GIF_REPOSITORY_FIT_AUDIT.md) and [UM-GIF Master Plan](UM_GIF_MASTER_PLAN.md).

# UniMemory 2.0 — Architecture & Implementation Blueprint (v2.0.0)

**Objective:** Evolve UniMemory into a reliable, deterministic, offline-first Cognitive Memory Engine preserving SQLite + WAL + FTS5 + Python AST without mandatory LLMs or external vector DBs.

## 1. Stage 0 — Empirical Repository Baseline
- **Git Branch / HEAD:** `master` @ `09a4fbe0978aebe292f646ed1fdda73d57a6ee2e`
- **Target Scope:** `packages/unimemory`
- **Discovered Source Files:** 13 (AST symbols: 0)
- **Discovered Test Files:** 3

## 2. Explicit Out-of-Scope Boundaries
- Mandatory LLM calls or external cloud embeddings inside core UniMemory
- External vector databases (Qdrant/Pinecone/Milvus) replacing SQLite/FTS5
- Unapproved modifications to UniGov, UniExec, or sibling packages
- Full rewrite of working SQLite + WAL + FTS5 foundation

## 3. Constitutional Invariants
| ID | Invariant | Requirement |
| :--- | :--- | :--- |
| `INV-UM-01` | Deterministic Offline-First Core | Preserve SQLite + WAL + FTS5 + Python AST foundation with zero mandatory LLMs, embeddings, or external vector DBs. |
| `INV-UM-02` | No Silent Failures or Silent Data Loss | Eliminate silent read-only/immutable DB fallbacks, swallowed FTS exceptions, and premature VFS pruning on truncated scans. |
| `INV-UM-03` | Fail-Closed Security Boundaries | Beacon path confinement must resolve canonical paths and symlinks, reject traversal escapes, and fail closed when strict mode has no active beacon. |
| `INV-UM-04` | Bitemporal & Provenance Integrity | Separate valid-time and transaction-time, preserve historical timestamps during JSONL sync, and keep retired facts out of current FTS5. |
| `INV-UM-05` | Human Always Decides High-Impact Promotions | Procedural memory invariants and high-impact promotions require explicit provenance, authority level, and human approval. |

## 4. Subsystems & Failure States
### 1A. Database Integrity Engine
- **Responsibility:** Explicit read/write connection lifecycle, structured DB exception taxonomy, versioned schema migrations, PRAGMA/integrity diagnostics, and atomic transaction + FTS5 helper.
- **Inputs:** db_path, open_mode, migration_scripts
- **Outputs:** sqlite3.Connection, schema_migrations ledger, diagnostic report
- **Failure States:** `DatabasePermissionError`, `DatabaseCorruptionError`, `DatabaseSchemaError`, `DatabaseMigrationError`

### 1B. Beacon Security Engine
- **Responsibility:** Canonical path confinement via Path.resolve(), symlink escape rejection, glob policy engine, and fail-closed enforcement when no active beacon exists.
- **Inputs:** target_path, operation, active_beacon, strict_mode
- **Outputs:** BeaconDriftCheckResult(allowed, reason_code, canonical_path)
- **Failure States:** `PATH_OUT_OF_SCOPE`, `SYMLINK_ESCAPE`, `NO_ACTIVE_BEACON_STRICT_DENY`

### 1C. Codebase VFS Integrity
- **Responsibility:** Generation-based incremental indexing (scan_id/generation_id), truncation detection on max_files, and safe pruning only after complete scans.
- **Inputs:** repo_root, max_files, file_hashes
- **Outputs:** codebase_symbols_vfs, vfs_file_hashes, scan_status(complete|truncated)
- **Failure States:** `SCAN_TRUNCATED_PRUNE_SKIPPED`, `AST_PARSE_ERROR`

### 2A. Semantic Graph Engine v2
- **Responsibility:** Exact + alias entity resolution, bounded SQLite neighborhood traversal, graph caching, and deterministic PPR without full-graph RAM load or unknown-entity fallback.
- **Inputs:** seed_entities, max_hops, max_nodes
- **Outputs:** bounded subgraph, deterministic PPR scores
- **Failure States:** `UNKNOWN_ENTITY_EMPTY_RESULT`, `GRAPH_BUDGET_EXCEEDED`

### 2B. Temporal Knowledge Engine
- **Responsibility:** Independent valid_from/valid_to and tx_from/tx_to timelines, fact retirement without history loss, FTS5 active-fact sync, and atomic historical JSONL import/export.
- **Inputs:** subject, predicate, object, valid_window, jsonl_stream
- **Outputs:** semantic_triplets, bitemporal point-in-time views
- **Failure States:** `ATOMIC_JSONL_ROLLBACK`, `TEMPORAL_WINDOW_INVALID`

### 2C. Unified Retrieval Fusion Engine
- **Responsibility:** Query analyzer, per-tier retrieval adapters, min-max/BM25 score normalization, cross-tier deduplication, deterministic tie-breaking, and explainable recall records.
- **Inputs:** query, project_scope, top_k, tier_weights
- **Outputs:** RankedRecallResult with score breakdown & provenance
- **Failure States:** `FTS_QUERY_ERROR_SURFACED`, `EMPTY_CANDIDATE_SET`

### 3A-3E. Memory Intelligence (Procedural, Episodic, Working, Consolidation, Decay)
- **Responsibility:** Independent Tier 5 Procedural Invariants with authority/approval, Episodic recurrence grouping, project-scoped Working Memory with bounded eviction, idempotent consolidation, and controlled forgetting/archival.
- **Inputs:** episodes, working_items, procedural_rules, approval_decision
- **Outputs:** procedural_invariants, episode_clusters, consolidated_facts, archived_records
- **Failure States:** `APPROVAL_REQUIRED_BLOCK`, `INVALID_EPISODE_STATUS`

### 4A-4E. Reliability, Recovery & Certification
- **Responsibility:** Idempotent resumable legacy migration, SQLite-consistent backup/restore, crash/concurrency stress suite, 10k-edge benchmark harness, Ruff 0 errors, and monorepo CI certification.
- **Inputs:** legacy_db, backup_dir, stress_workers
- **Outputs:** verified backup, benchmark report, release certification
- **Failure States:** `BACKUP_INTEGRITY_MISMATCH`, `CONCURRENCY_DEADLOCK`

## 6. Threat Model & Adversarial Scenarios
| Threat | Defense | Adversarial Test |
| :--- | :--- | :--- |
| Silent DB read-only/immutable fallback masks write permission or lock failures and corrupts caller assumptions. | Separate explicit READ_ONLY vs READ_WRITE connection modes and raise typed DB exceptions on open/pragma failures. | test_db_write_mode_fails_loudly_on_readonly_file |
| Symlink or '..' path traversal bypasses Beacon fnmatch/substring in_scope_paths check. | Resolve paths via Path.resolve(strict=False), reject symlink escapes outside workspace root, and replace substring matching with canonical boundary checks. | test_beacon_blocks_symlink_escape_and_dotdot_traversal |
| VFS scan hitting max_files breaks early and prunes valid previously indexed files beyond limit. | Track scan_generation_id and scan_complete flag; forbid pruning when scan is truncated. | test_vfs_truncated_scan_preserves_existing_beyond_limit_symbols |

## 7. Workstreams & Live Execution Tracker
| Workstream | Stage | Dependencies | Verify Command | Status |
| :--- | :--- | :--- | :--- | :--- |
| `UM2-01` | Phase 0 — Forensic Baseline & Design Freeze | — | `pytest packages/unimemory/tests -v` | `COMPLETED` |
| `UM2-02` | Phase 1 — Integrity & Security | UM2-01 | `pytest packages/unimemory/tests -v` | `COMPLETED` |
| `UM2-03` | Phase 1 — Integrity & Security | UM2-02 | `pytest packages/unimemory/tests -v` | `COMPLETED` |
| `UM2-04` | Phase 1 — Integrity & Security | UM2-03 | `pytest packages/unimemory/tests -v` | `COMPLETED` |
| `UM2-05` | Phase 1 — Integrity & Security | UM2-03, UM2-04 | `pytest packages/unimemory/tests -v` | `COMPLETED` |
| `UM2-06` | Phase 1 — Integrity & Security | UM2-01 | `pytest packages/unimemory/tests -v` | `COMPLETED` |
| `UM2-07` | Phase 1 — Integrity & Security | UM2-01 | `pytest packages/unimemory/tests/test_beacon.py -v` | `COMPLETED` |
| `UM2-08` | Phase 1 — Integrity & Security | UM2-07 | `pytest packages/unimemory/tests/test_beacon.py -v` | `COMPLETED` |
| `UM2-09` | Phase 1 — Integrity & Security | UM2-02, UM2-03, UM2-04, UM2-05, UM2-06, UM2-07, UM2-08 | `pytest packages/unimemory/tests -v` | `COMPLETED` |
| `UM2-10` | Phase 2 — Cognitive Retrieval & Temporal Knowledge | UM2-09 | `pytest packages/unimemory/tests -v` | `COMPLETED` |
| `UM2-11` | Phase 2 — Cognitive Retrieval & Temporal Knowledge | UM2-10 | `pytest packages/unimemory/tests -v` | `COMPLETED` |
| `UM2-12` | Phase 2 — Cognitive Retrieval & Temporal Knowledge | UM2-11 | `pytest packages/unimemory/tests -v` | `COMPLETED` |
| `UM2-13` | Phase 2 — Cognitive Retrieval & Temporal Knowledge | UM2-04 | `pytest packages/unimemory/tests -v` | `COMPLETED` |
| `UM2-14` | Phase 2 — Cognitive Retrieval & Temporal Knowledge | UM2-13 | `pytest packages/unimemory/tests -v` | `COMPLETED` |
| `UM2-15` | Phase 2 — Cognitive Retrieval & Temporal Knowledge | UM2-13, UM2-14 | `pytest packages/unimemory/tests -v` | `COMPLETED` |
| `UM2-16` | Phase 2 — Cognitive Retrieval & Temporal Knowledge | UM2-02, UM2-10 | `pytest packages/unimemory/tests -v` | `COMPLETED` |
| `UM2-17` | Phase 2 — Cognitive Retrieval & Temporal Knowledge | UM2-16 | `pytest packages/unimemory/tests -v` | `COMPLETED` |
| `UM2-18` | Phase 2 — Cognitive Retrieval & Temporal Knowledge | UM2-17 | `pytest packages/unimemory/tests -v` | `COMPLETED` |
| `UM2-19` | Phase 2 — Cognitive Retrieval & Temporal Knowledge | UM2-10, UM2-11, UM2-12, UM2-13, UM2-14, UM2-15, UM2-16, UM2-17, UM2-18 | `pytest packages/unimemory/tests -v` | `COMPLETED` |
| `UM2-20` | Phase 3 — Memory Intelligence | UM2-13, UM2-16 | `pytest packages/unimemory/tests -v` | `COMPLETED` |
| `UM2-21` | Phase 3 — Memory Intelligence | UM2-16 | `pytest packages/unimemory/tests -v` | `COMPLETED` |
| `UM2-22` | Phase 3 — Memory Intelligence | UM2-04 | `pytest packages/unimemory/tests -v` | `COMPLETED` |
| `UM2-23` | Phase 3 — Memory Intelligence | UM2-20, UM2-21, UM2-22 | `pytest packages/unimemory/tests -v` | `COMPLETED` |
| `UM2-24` | Phase 3 — Memory Intelligence | UM2-13, UM2-20, UM2-21, UM2-22, UM2-23 | `pytest packages/unimemory/tests -v` | `COMPLETED` |
| `UM2-25` | Phase 4 — Reliability, Recovery & Certification | UM2-04, UM2-13, UM2-20 | `pytest packages/unimemory/tests -v` | `COMPLETED` |
| `UM2-26` | Phase 4 — Reliability & Certification | UM2-04, UM2-25 | `pytest packages/unimemory/tests -v` | `COMPLETED` |
| `UM2-27` | Phase 4 — Reliability & Certification | UM2-02, UM2-03, UM2-04, UM2-05, UM2-06, UM2-07, UM2-08, UM2-09, UM2-10, UM2-11, UM2-12, UM2-13, UM2-14, UM2-15, UM2-16, UM2-17, UM2-18, UM2-19, UM2-20, UM2-21, UM2-22, UM2-23, UM2-24, UM2-25, UM2-26 | `pytest packages/unimemory/tests -v` | `COMPLETED` |
| `UM2-28` | Phase 4 — Reliability & Certification | UM2-11, UM2-12, UM2-13, UM2-14, UM2-15, UM2-16, UM2-17, UM2-18, UM2-19, UM2-27 | `pytest packages/unimemory/tests -v` | `COMPLETED` |
| `UM2-29` | Phase 4 — Reliability & Certification | UM2-27, UM2-28 | `ruff check packages/unimemory && pytest packages/unimemory/tests -v` | `COMPLETED` |
| `UM2-30` | Phase 4 — Reliability & Certification | UM2-01, UM2-02, UM2-03, UM2-04, UM2-05, UM2-06, UM2-07, UM2-08, UM2-09, UM2-10, UM2-11, UM2-12, UM2-13, UM2-14, UM2-15, UM2-16, UM2-17, UM2-18, UM2-19, UM2-20, UM2-21, UM2-22, UM2-23, UM2-24, UM2-25, UM2-26, UM2-27, UM2-28, UM2-29 | `pytest packages/unimemory/tests -v` | `COMPLETED` |

## 8. Release & Certification Gates
| Gate | Name | Pass Condition |
| :--- | :--- | :--- |
| `GATE-P1` | Phase 1 — Integrity & Security (P0) | Silent DB fallback eliminated; explicit RO mode tested; migration framework works; VFS incomplete-scan pruning impossible; Beacon canonical confinement & strict fail-closed verified; adversarial suite passes. |
| `GATE-P2` | Phase 2 — Retrieval & Temporal (P1) | No full graph load for local retrieval; exact/alias entity resolution; unknown entity returns empty; valid/tx-time queries work; JSONL historical round-trip lossless; FTS5 excludes retired facts; deterministic ranking; 10k-edge benchmark recorded. |
| `GATE-P3` | Phase 3 — Memory Intelligence (P1-P2) | Independent Procedural Memory implemented with provenance/authority; episodic recurrence works; project-scoped working memory; idempotent consolidation; human approval on high-impact promotion; expiry/archival verified. |
| `GATE-P4` | Phase 4 — Reliability & Certification (Release) | Resumable idempotent legacy migration; backup/restore verified; crash/concurrency tests pass; performance benchmarks documented; Ruff 0 errors; monorepo CI green; final forensic audit clear. |

## 9. Open Risks & Unverified Assumptions
- Working memory schema migration from global key PK to composite (project_scope, key) requires careful backward-compatible data migration.
- Legacy DB migrator must handle existing ~/.unicortex/brain_memory.db rows idempotently without data loss.
