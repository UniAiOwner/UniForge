# UPIS — Appendix B Repository-Level Compatibility & Forensic Audit

**Audit Type:** Strictly Read-Only Repository Forensic Audit (Zero source edits, zero DB migrations, zero Git mutations)  
**Target Repository:** `/media/uniai/UniAi/PROJECTS_MIGRATED/UniForge`  
**Spec Baseline:** [UPIS_MASTER_ARCHITECTURE_V1.md](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniForge/PLANNING/upis/UPIS_MASTER_ARCHITECTURE_V1.md)  
**Date:** 2026-12-08  

> **Spec Completeness Note:** `UPIS_MASTER_ARCHITECTURE_V1.md` (317 lines) summarizes §§16–24 (`lines 275–276`) and §§25–27 (`lines 278–279`). Any standalone sub-clauses of §§17–24 or §27 not expanded in `UPIS_MASTER_ARCHITECTURE_V1.md` are marked **`UNVERIFIED`**.

---

## 1. Executive Summary

1. **No Duplicate Knowledge Engine Needed:** `packages/unimemory/src/unimemory/project_intelligence/` (`UM-PIE`) already implements a deterministic Markdown/frontmatter/JSON/AST extractor, 4-dimension truth separation (`PlanStatus`, `ImplementationStatus`, `VerificationStatus`, `DeploymentStatus`), conflict detection, FTS5 indexing, and startup crash recovery (`project_processing_runs`). Creating a separate engine in `packages/upis/` from scratch would duplicate `UM-PIE`.
2. **`brain_memory.db` Ingestion != Project Isolation:** Although `UPIS_MASTER_ARCHITECTURE_V1.md` was successfully ingested into `~/.unicortex/brain_memory.db` (`42` items, `Plan=PROPOSED`, `Impl=NOT_STARTED`, `Ver=NOT_VERIFIED`), forensic inspection proves `~/.unicortex/brain_memory.db` is **not project-isolated** (`semantic_triplets`, `entity_aliases`, `cognitive_beacons`, and `memory_fts` with `project='GLOBAL'` leak across projects).
3. **Key Cross-Module Gaps Before Phase 1:**
   - **UM-PIE:** In-place `UPDATE`/`INSERT OR REPLACE` mutations in `reconciler.py` and `project_intelligence/engine.py` break strict bitemporal/document-version immutability; no `as_of` point-in-time reconstruction; no `PENDING_APPROVAL -> APPROVED -> INTEGRATED` proposal staging; no FTS5 rebuild utility.
   - **UniBus:** Lacks `schema_version` on `EventRecord`/`bus_events` and lacks idempotency deduplication (`publish_event()` raises `sqlite3.IntegrityError` on duplicate `event_id`).
   - **UniWatch:** Emits events **only on audit violations** (`watch.syntax_violation`), discards inotify event masks (`create`/`modify`/`delete`), and ignores `.md`/`.txt`/`.rst` documentation files.
   - **UniVerify:** Has zero SQLite persistence; `UniGovVerificationAdapter.verify_task_workspace()` discards `EvidenceManifest` and `AttestationEnvelope`; CLI lacks `--json` export.
   - **UniExec:** `ExecutionRequest` and `ExecutionResult` lack `project_id`, `source_revision` / `git_commit`, and UPIS `EXECUTION_EVIDENCE` export.
   - **UniSkill:** Routing APIs (`route_skills_for_task`, `discover_and_route_skills`) do not accept `ProjectContext` or project lifecycle stage.
   - **UniGov:** Stores `.unigov/state.db` per project; collapses planning/execution/verification into a 10-state `tasks.status` enum; `ingested_docs` overwrites via `INSERT OR REPLACE`; `proposals.py` uses filesystem JSON rather than a bitemporal SQLite proposal lifecycle.

---

## 2. Eight Mandatory Module Investigations

### 2.1 UM-PIE (`packages/unimemory/src/unimemory/project_intelligence/`)
- **Files:** `__init__.py`, `authority.py`, `extractor.py`, `reconciler.py`, `engine.py`.
- **Schema (`packages/unimemory/src/unimemory/db.py:385-472`, Migration v6):** `project_sources`, `project_knowledge`, `project_conflicts`, `project_processing_runs`.
- **Capabilities Verified:**
  - Deterministic extraction of headings, bullets, frontmatter, JSON, Python AST (`codebase_vfs._extract_python_ast_symbols`), and regex symbols.
  - 4 independent status dimensions (`authority.py`), conflict logging (`AUTHORITY_VIOLATION`, `CONTRADICTORY_REQUIREMENT`, `REINTRODUCED_SUPERSEDED`, `EXPLICIT_CONFLICT`), `memory_fts` indexing, and `SemanticGraphManager.add_fact()` integration (`reconciler.py:319-327`).
  - Root confinement + symlink escape denial + deleted-source FTS cleanup (`project_intelligence/engine.py`).
- **8 Forensic Questions (Verified Answers):**
  1. **Does UM-PIE's bitemporal model cover UPIS's complete temporal requirements?** **Partially / No.** `project_knowledge` has `valid_from`, `valid_to`, `tx_from`, `tx_to`, `revision`, `superseded_by` (`db.py:408-431`), and `ProjectKnowledgeItem` omits `tx_from`/`tx_to` (`models.py:126-145`). Critically:
     - `ProjectIntelligenceEngine` has **no** point-in-time (`valid_at`, `tx_at`) reconstruction query (`get_project_state()` hard-filters `is_current = 1`, `engine.py:277-309`).
     - `reconciler.py:141-152` mutates `implementation_status`, `verification_status`, and `tx_from` **in-place** via `UPDATE` instead of closing `tx_to` and inserting a new revision.
     - `project_sources` uses `INSERT OR REPLACE` (`project_intelligence/engine.py:155-168`), overwriting prior document versions (`content_hash`, `source_version`).
  2. **Is project isolation already supported or only conceptual?** Supported at the **Python API** level (`UniMemoryEngine(db_path=...)` in `engine.py:33-34`), **not** inside a single shared DB (`semantic_triplets`, `entity_aliases`, `cognitive_beacons`, and `memory_fts` `project='GLOBAL'` leak across scopes).
  3. **Are FTS5 indexes project-scoped and rebuildable?** `memory_fts` (`db.py:228-235`) has a `project` column, **but** `SemanticGraphManager.add_fact()` hardcodes `project='GLOBAL'` (`semantic.py:194`) and `UnifiedRetriever.recall()` matches `OR project = 'GLOBAL'` (`retriever.py:156-158`). **No FTS5 rebuild function exists**, and because `semantic_triplets` lacks `project_scope`, semantic facts could not be rebuilt with project attribution.
  4. **Are entity resolution and bounded graph traversal available?** Available in `SemanticGraphManager` (`resolve_entities`, `get_local_neighborhood(max_hops=2, max_edges=500)`, `compute_hipporag_pagerank` in `semantic.py:58-117, 300-415`) **without** `project_scope` filtering and **without** entity alias merging. UM-PIE (`reconciler.py:135`) only does exact `lower(canonical_name)` matching.
  5. **Are knowledge proposals and approval lifecycle implemented?** **No.** `sync_project_knowledge()` (`project_intelligence/engine.py:95-252`) auto-commits inside `db_transaction`. `PENDING_APPROVAL -> ACTIVE` exists only in Tier 5 `ProceduralMemoryManager` (`procedural.py:207, 260-324`), not in UM-PIE.
  6. **Can existing schema support multi-project intelligence without leakage?** **No** in a shared DB (blocked by unscoped `semantic_triplets`, `entity_aliases`, `cognitive_beacons`, and `project='GLOBAL'` FTS entries).
  7. **Is reusing `~/.unicortex/brain_memory.db` safe for UPIS?** **No.** It is a shared global DB with active leakage vectors and auto-commit behavior.
  8. **Separate UPIS DB vs evolving UM-PIE with per-project DBs?** **Evolve UM-PIE with per-project SQLite DBs** (already supported by `UniMemoryEngine(db_path=...)`), adding immutable document versions, append-only bitemporal updates, `as_of` queries, proposal staging, and FTS rebuild, while keeping `~/.unicortex/brain_memory.db` for global/cross-project memory.

### 2.2 UniMemory (`packages/unimemory/`)
- **Substrate Modules:** `config.py`, `db.py`, `models.py`, `beacon.py` (Tier 0), `working.py` (Tier 1), `episodic.py` (Tier 2), `semantic.py` (Tier 3), `codebase_vfs.py` (Tier 4), `procedural.py` (Tier 5), `retriever.py`, `engine.py`, `cli.py`.
- **Minor Substrate Bug Observed:** `WorkingMemoryManager.prune_expired()` (`working.py:205-213`) deletes from `memory_fts` with `doc_id = k` instead of `f"{project_scope}:{key}"`, leaving orphaned FTS rows.

### 2.3 UniGov (`packages/unigov/`)
- **Version:** `0.9.4`; CLI: `unigov`, `antigravity-pm` (`68` commands in `cli.py`).
- **Persistence:** `<project_root>/.unigov/state.db` (plus `~/.unigov/registry.json`, `~/.antigravity/ecosystem.db`, `.unigov/ast_cache.db`, `.unigov/error_logs/events.db`).
- **Core Interfaces:** `TaskStatus` 10-state FSM & `transition_task` / `claim_task` (`state_machine.py:16-399`), `invariants` table & `apply_topological_phase_locks` (`invariants.py:25-129`), `mcp_lifecycle.py` (`grant_human_approval`, `submit_evidence_and_verify`), `proposals.py` (`.unigov/proposals/<slug>/delta_spec.json`), `EvolutionLedger` (`evolution.py:198-235`).
- **Gaps:** `tasks.status` collapses lifecycle dimensions; `ingested_docs` overwrites (`INSERT OR REPLACE`); `.antigravity` legacy path residue (`ecosystem.py:9`).

### 2.4 UniVerify (`packages/univerify/`)
- **Version:** `2026.1.0`; CLI: `univerify` (`11` commands in `cli.py`).
- **Persistence:** **None** (zero SQLite DBs; in-memory Pydantic models only).
- **Core Interfaces:** `Gatekeeper.verify_code_with_evidence()` returning `(GateResult, EvidenceManifest, AttestationEnvelope)` (`gatekeeper.py:53`), `Z3ProofResult` (`models.py:40-51`), `UniGovVerificationAdapter` (`integrations/unigov_adapter.py:19-61`), `UniBusLifecyclePublisher` (`integrations/unibus_publisher.py:15-75`).
- **Gaps:** `UniGovVerificationAdapter.verify_task_workspace()` discards `EvidenceManifest` and `AttestationEnvelope`; CLI has no `--json` or `--export-manifest`; events are `univerify.gate.*`, not `upis.*`.

### 2.5 UniExec (`packages/uniexec/`)
- **Version:** `2.0.0` (`pyproject.toml`); CLI: `uniexec`.
- **Persistence:** `${UNICORTEX_HOME:-~/.unicortex}/uniexec/` (`signing.key`, `audit.db`, `audit.checkpoint`, `revocations.db`).
- **Core Interfaces:** `UniExecEngine.execute(request, context)` (`engine.py:13-175`), `ExecutionRequest` (`models.py:17-27`), `ExecutionResult` (`models.py:30-40`), `ExecutionSessionManager` (`session.py:158-218`), `LinuxBubblewrapBackend` (`platforms/linux.py`), `build_uniforge_host_actions()` (`adapters.py:278-291`).
- **Gaps:** No `project_id`, `source_revision` / `git_commit`, or `impact_level` on `ExecutionRequest`/`ExecutionResult`; `UniExecEngine` does not emit `upis.*` events or structured `EXECUTION_EVIDENCE`.

### 2.6 UniWatch (`packages/uniwatch/`)
- **Version:** `2026.1.0`; CLI: `uniwatch`.
- **Persistence:** **None** (stateless in-memory).
- **Core Interfaces:** `NativeInotify` (`inotify.py:31-146`), `WatcherLoop` (`watcher.py:72-177`), `UniWatchEngine` (`engine.py:14-82`), `dispatch_reflex_alert()` (`sentinel.py:64-96`).
- **Gaps:** Only triggers `on_violation` / `watch.syntax_violation` on audit failures; discards inotify `mask` (`watcher.py:113`); excludes `.md`/`.txt`/`.rst` (`config.py:9-19`); does not dynamically watch newly created subdirectories.

### 2.7 UniBus (`packages/unibus/`)
- **Transport:** SQLite WAL (`~/.unicortex/unibus.db`, `db.py:77-123`) + UDS fast-path (`/run/user/<uid>/unibus.sock`, `uds.py:53-239`) + `work_leases` mutexes (`bus.py:225-378`).
- **Core Interfaces:** `EventRecord` (`models.py:99-115`), `UniBus.publish_event()`, `poll_events()`, `claim_event()`, `resolve_event()`.
- **Gaps:** No `schema_version` on `EventRecord`/`bus_events`; no `idempotency_key` (duplicate `event_id` raises `IntegrityError`); UDS `sign_ipc_payload`/`verify_ipc_payload` unused; no `schema_migrations` table.

### 2.8 UniSkill (`packages/uniskill/`)
- **Version:** `2026.1.0`; CLI: `uniskill`.
- **Core Interfaces:** `route_skills_for_task()` (`router.py:37-109`), `discover_and_route_skills()` (`discovery.py:155-236`), `adaptive_route_with_benchmarks()` (`orchestration.py:85-108`), `evaluate_skill_for_project()` (`evaluator.py:20-80`).
- **Gaps:** Does not accept UPIS `ProjectContext` or project lifecycle stage; `uniskill/__init__.py` exports only `__version__`.

### 2.9 Root Monorepo Conventions (`pyproject.toml`, `src/uniforge/`)
- Root `uniforge` (`1.0.0`) discovers packages in `packages/<name>/` (`doctor.py:23-50`).
- Uses `.unigov/state.db` per project, `.uniforge/` (`repos.json`, `.uniforgeignore`), and `~/.unicortex/` globally.
- Root and sibling packages (other than `unimemory` v1–v6) use ad-hoc `PRAGMA table_info` + `ALTER TABLE` instead of a versioned migration runner.
