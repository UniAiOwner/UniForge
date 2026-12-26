# UPIS Phase 8 Controlled Single-Host Pilot Execution Report

**Protocol:** UADP v1.0  
**Pilot Mode:** Bounded Single-Host Sandbox Pilot (`LocalFileKeyProvider`, Global Intelligence Disabled)  
**Test Suite:** `packages/unimemory/tests/test_upis_phase8_pilot.py::test_p8_controlled_single_host_pilot_workflows_a_through_h`

---

## 1. Pilot Identity & Configuration
- **Pilot Project:** `pilot_proj` (isolated sandbox repository with `SPEC.md` + `ledger.py`)
- **Storage Isolation:** Dedicated isolated pilot storage (`keys/` `0o700`, `0o600` key files, `bus.db`, `intelligence.db`, `project_registry.db`, `global_intelligence.db`)
- **Key Configuration:** `LocalFileKeyProvider` (`HMAC-SHA256` for `uniwatch` & `uniexec`, `Ed25519` keypair for `univerify`); `ExternalKmsKeyProvider` unprovisioned
- **Global Sharing Policy:** Disabled (`authorized = False`, deny-by-default verified)

## 2. Executed Workflows & Results
- **Workflow A (Registration & Governance):** Project registered cleanly; `GlobalIntelligenceLayer.submit_candidate()` blocked with `GlobalGovernanceError`.
- **Workflow B & C (`UniWatch` + Signed Events):** Live `audit_file` -> signed `watch.source_changed` -> `UniBus` -> `UniBusAdapter.drain_topic()` -> `PROCESSED`; duplicate check `duplicate=True`; forged signature rejected (`INVALID_SIGNATURE`).
- **Workflow D (`UniExec`):** Live `UniExecEngine.execute()` -> signed `exec.completed` -> `PROCESSED`; execution outcome preserved separately from verification.
- **Workflow E (`UniVerify`):** Live `Gatekeeper.verify_code_with_evidence()` -> Ed25519 signed `verify.passed` -> `PROCESSED`.
- **Workflow F (Proposal Governance & Read-Only Doctor):** `adapter:univerify` approval blocked (`ApprovalGovernanceError`); `upis doctor --verbose --json` returned `healthy=True`, `dependency_dag.passed=True`, `0` bytes altered across storage/WAL/SHM files.
- **Workflow G (Recovery & Replay):** Transient `RuntimeError` -> `RETRY_PENDING` -> `safe_replay_event` -> `PROCESSED`.
- **Workflow H (Backup & Restore):** Online `backup_database` (`integrity_ok=True`) -> isolated disposable `restore_database` (`integrity_ok=True`, `PRAGMA quick_check == ['ok']`).

## 3. Multi-Day Observation Notice
- Because this pilot ran inside a bounded automated certification session (not a multi-day daemon soak), continuous multi-day observation is **not claimed**. Daily operational checks should follow `UPIS_PHASE_8_OPERATIONAL_RUNBOOK.md`.
