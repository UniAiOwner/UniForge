# UPIS Phase 6 Stage A Baseline

**Date:** 2026-12-08  
**Branch:** `feature/univerify-2.0`  
**Global Brain-Memory DB SHA-256:** `d61a04016e8ba68fe44370e196edf70b376dafcd8d40b3868adabd5f516acc7a`

---

## 1. Plan Ingestion Proof
- Saved `PLANNING/upis/UPIS_PHASE_6_EXECUTION_MANDATE.md`.
- Synced `PLANNING/upis/` into isolated `.uniforge/projects/uniforge_upis/intelligence.db`: `discovered=37, changed=11, skipped_unchanged=26, extracted=181, errors=0` in `258.72ms`.
- Verified `~/.unicortex/brain_memory.db` SHA-256 remained unchanged (`d61a04016e8ba68fe44370e196edf70b376dafcd8d40b3868adabd5f516acc7a`).

## 2. Authoritative Module Ownership Inventory
| Module | Root Path | Verified Primary APIs & Schemas | Baseline Tests |
| :--- | :--- | :--- | :--- |
| `UniBus` | `packages/unibus/src/unibus/` | `UniBus.publish_event`, `poll_events`, `claim_event`, `claim_next_event`, `resolve_event`, `nack_event`, `bus_events` SQLite WAL + UDS | 29 passed |
| `UniWatch` | `packages/uniwatch/src/uniwatch/` | `UniWatchEngine.check_file/check_tree`, `audit_file() -> FileWatchAuditResult`, `WatcherLoop`, `dispatch_reflex_alert()` (`watch.syntax_violation`) | 27 passed |
| `UniVerify` | `packages/univerify/src/univerify/` | `Gatekeeper.verify_code_with_evidence() -> (GateResult, EvidenceManifest, AttestationEnvelope)`, `KeyRecord`, `verify_evidence_bundle()` | 92 passed |
| `UniExec` | `packages/uniexec/src/uniexec/` | `UniExecEngine.execute(ExecutionRequest, PolicyContext) -> ExecutionResult`, `AuditRecord`, `SQLiteAuditSink`, `_load_or_create_signing_key()` (`0o600`, `O_NOFOLLOW`), `cryptography` 50.0.2 | 178 passed, 18 skipped |
| `UniGov` | `packages/unigov/src/unigov/` | `.unigov/state.db`, `UniGovReadOnlyAdapter` (read-only boundary preserved) | 244 passed (standalone) |
| `UniMemory / UM-PIE` | `packages/unimemory/src/unimemory/` | `UniMemoryEngine`, `ProjectIntelligenceEngine`, `ProjectRegistry`, `KnowledgeProposalManager`, `ProjectContextAssembler`, `ChangeImpactEngine`, `RequirementTraceabilityEngine` | 70 passed |
| `UniForge CLI` | `src/uniforge/cli.py` | Root `typer.Typer` app (`repo`, `spec`, `task`, `android`, `design`, `invent`, `activate`, `doctor`, `handoff`) | 44 passed, 2 pre-existing DAG failures |

## 3. Pre-Existing Root Dependency Cycle Finding (§12.1)
- Root tests `tests/test_doctor.py::test_real_monorepo_packages_and_dag_pass` and `tests/test_autonomous_benchmark.py::test_autonomous_10_step_benchmark_on_synthetic_repo` fail on: `Circular dependency detected: uniexec -> univerify -> uniexec`.
- Observed imports/deps causing this cycle:
  - `packages/uniexec/pyproject.toml:22` declares `"univerify>=2026.1.0"` and `packages/uniexec/src/uniexec/adapters.py:94` imports `from univerify.gatekeeper import Gatekeeper`.
  - `packages/univerify/src/univerify/test_runner.py:13` and `packages/univerify/src/univerify/execution/uniexec_adapter.py:100,101,223,315` import `uniexec.*`.
- Phase 6 keeps `packages/unimemory/` free of circular dependencies on `uniexec`/`univerify` by using typed/duck-typed event envelopes and runtime adapter bridges.
