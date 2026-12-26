# UPIS API & Event Contract Gap Report

**Date:** 2026-12-08  
**Evidence Basis:** Read-only inspection of `packages/*` vs [UPIS_MASTER_ARCHITECTURE_V1.md](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniForge/PLANNING/upis/UPIS_MASTER_ARCHITECTURE_V1.md)  

> Detailed standalone sub-clauses of UPIS §§17–24 beyond §3, §7, §11, and §§16–24 in `UPIS_MASTER_ARCHITECTURE_V1.md` are **UNVERIFIED**.

---

## 1. Contract Gaps by Module

### 1.1 UM-PIE (`packages/unimemory/`)
- **Missing `as_of` Bitemporal Query API:** `ProjectIntelligenceEngine` lacks `query_state_at(project_scope, valid_at, tx_at)` and `ProjectKnowledgeItem` omits `tx_from`/`tx_to`.
- **Missing Immutable Document Versioning:** `project_sources` overwrites `content_hash`/`source_version` on re-sync (`INSERT OR REPLACE`).
- **Missing Proposal Staging API:** `sync_project_knowledge()` auto-commits; no `create_proposal` / `approve_proposal` / `reject_proposal` / `integrate_proposal` lifecycle exists for project knowledge.
- **Missing FTS5 Rebuild API:** No `rebuild_fts_index()` method exists; `WorkingMemoryManager.prune_expired()` (`working.py:205-213`) uses wrong `doc_id` format.

### 1.2 UniBus (`packages/unibus/`)
- **Missing `schema_version`:** `EventRecord` (`models.py:99-115`) and `bus_events` (`db.py:53-64`) have no `schema_version` / `event_version` column.
- **Missing Idempotent Publish:** `publish_event()` (`bus.py:384-423`) lacks `idempotency_key` and raises `sqlite3.IntegrityError` on duplicate `event_id` rather than deduplicating safely.
- **Unauthenticated UDS:** `sign_ipc_payload` / `verify_ipc_payload` (`uds.py:35-50`) are unused in UDS transport.

### 1.3 UniWatch (`packages/uniwatch/`)
- **Violations-Only Callback:** `WatcherLoop` (`watcher.py:79, 167`) only calls `on_violation` and publishes `watch.syntax_violation` when `audit_file()` fails. Clean saves, creates, and deletes emit nothing.
- **Lost Event Type:** `WatcherLoop._iter_events()` discards the inotify `mask` (`watcher.py:113`), `DEFAULT_EVENT_MASK` omits `IN_CREATE`/`IN_DELETE`/`IN_MOVED_FROM` (`inotify.py:25`), and mtime fallback ignores deletions.
- **Doc Extensions Excluded:** `MONITORED_EXTENSIONS` (`config.py:9-19`) excludes `.md`, `.txt`, `.rst`, `.adoc`.
- **No Dynamic Directory Watch:** New subdirectories created after `start()` are not watched.

### 1.4 UniVerify (`packages/univerify/`)
- **Adapter Discards Evidence:** `UniGovVerificationAdapter.verify_task_workspace()` (`unigov_adapter.py:46-59`) discards `EvidenceManifest` and `AttestationEnvelope`, returning only a flat summary dict.
- **No JSON/Manifest CLI Export:** `cli.py` (11 commands) has no `--json` or `--export-manifest` flag.
- **Event Naming:** `UniBusLifecyclePublisher` (`unibus_publisher.py:42-75`) emits `univerify.gate.*`, not `upis.evidence.linked`.

### 1.5 UniExec (`packages/uniexec/`)
- **Missing Revision & Project Context:** `ExecutionRequest` (`models.py:17-27`) and `ExecutionResult` (`models.py:30-40`) have no `project_id`, `source_revision` / `git_commit`, `document_version`, or `impact_level`.
- **No `EXECUTION_EVIDENCE` / `upis.*` Emission:** `UniExecEngine` does not emit `upis.*` lifecycle or evidence events to `UniBus`.

### 1.6 UniGov (`packages/unigov/`)
- **Collapsed Status Enum:** `tasks.status` (`state_machine.py:16-26`) collapses planning, execution, verification, and lifecycle into one 10-state enum instead of UPIS's 5 dimensions (§11).
- **Overwriting `ingested_docs`:** Re-ingestion overwrites `file_hash` (`INSERT OR REPLACE`) without immutable document history.
- **File-Based Proposals:** `proposals.py` uses `.unigov/proposals/<slug>/delta_spec.json` (`DRAFT`/`APPLIED`) rather than a bitemporal SQLite proposal table.
- **Legacy `.antigravity` Path:** `ecosystem.py:9` hardcodes `~/.antigravity/ecosystem.db`.

### 1.7 UniSkill (`packages/uniskill/`)
- **No `ProjectContext` Routing Input:** `route_skills_for_task()` (`router.py:37-109`) and `discover_and_route_skills()` (`discovery.py:155-236`) do not accept `ProjectContext` or project lifecycle stage.
- **Empty `__init__.py`:** `uniskill/__init__.py` exports only `__version__`.
