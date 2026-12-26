# UPIS Phase 6 Ecosystem Adapter Report

**Date:** 2026-12-08  
**Module Boundary:** `packages/unimemory/src/unimemory/project_intelligence/adapters.py` (+ `on_file_audited` hook in `packages/uniwatch/src/uniwatch/watcher.py`)

---

## 1. Adapter Inventory & Authority Matrix

| Adapter | Source Authority Consumed | Event Types Supported | Output Behavior | Tests & Status |
| :--- | :--- | :--- | :--- | :--- |
| `UniWatchAdapter` | `uniwatch.watcher.audit_file()` / `FileWatchAuditResult` / `WatcherLoop` | `watch.source_discovered`, `watch.source_changed`, `watch.source_deleted`, `watch.hash_changed`, `watch.syntax_violation`, `watch.monitoring_error` | Confines paths to `project_root`, verifies hash change vs `project_sources`, stages `PENDING_APPROVAL` doc proposal (`actor_id='adapter:uniwatch'`). Never marks verified. | PASS (`test_p6_workflow_a_b_c_live_adapters_via_unibus`) |
| `UniVerifyAdapter` | `univerify.gatekeeper.Gatekeeper.verify_code_with_evidence()` (`GateResult`, `EvidenceManifest`) | `verify.started`, `verify.completed`, `verify.passed`, `verify.failed`, `verify.evidence_invalidated`, `verify.unavailable` | Stages `VERIFICATION_REPORT` evidence proposal preserving `decision_status`, `manifest_digest`, `blockers`. Promotes only `verification_status` upon human approval+integration. | PASS (`test_p6_workflow_a_b_c_live_adapters_via_unibus`) |
| `UniExecAdapter` | `uniexec.engine.UniExecEngine.execute()` (`ExecutionResult`, `AuditRecord`) | `exec.started`, `exec.completed`, `exec.failed`, `exec.blocked`, `exec.cancelled`, `exec.evidence_produced` | Stages `IMPLEMENTATION_REPORT` evidence proposal (`verification_inferred=False`). Never marks `VERIFIED`. | PASS (`test_p6_workflow_a_b_c_live_adapters_via_unibus`) |
| `UniBusAdapter` | `unibus.UniBus` (`publish_event`, `claim_next_event`, `resolve_event`, `nack_event`) | Transport envelope wrapper for all registered topics | Reuses UniBus WAL queue + UDS; runs `EventSecurityProcessor` before domain dispatch; resolves processed/terminal events; `nack_event` on retryable errors (`max_retries=3`). | PASS (`test_p6_workflow_a_b_c_live_adapters_via_unibus`, `test_p6_event_security_adversarial_replay_key_rotation_and_retries`) |

## 2. Truth Separation & Governance Verification
- **Authority Preservation fix (`comparison.py` & `authority.py`):** Evidence proposals originating from `IMPLEMENTATION_AUTHORITY_SOURCES` / `VERIFICATION_AUTHORITY_SOURCES` emit non-conflicting `"EXTENSION"` operations promoting ONLY their respective axis while preserving `APPROVED` plan status, `entity_type`, and `description`.
- **Self-Approval Hardening (`proposals.py`):** Explicitly rejects `actor_id` prefixes (`agent:`, `agent-`, `adapter:`, `system:`, `um-pie`, `upis-`, `bot:`) regardless of `actor_type`, and rejects any actor whose ID matches the initial `DETECTED` stager.
