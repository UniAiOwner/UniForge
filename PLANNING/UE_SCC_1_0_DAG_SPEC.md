# UE-SCC 1.0 — UniExec 2.0 Security Certification Campaign DAG

## Campaign Overview
Autonomous phase-gated security certification campaign for `packages/uniexec` (`UniExec 2.0`) under `UniGov` task governance (with strict Non-Self-Certification: independent verification & Founder approval required).

## Phases & Workstreams

### [UE-P0] Phase 0 — Campaign Initialization & Repository Baseline
- Tasks: `UE-0001`..`UE-0015`
- Scope: Branch `campaign/ue-scc-1.0`, file/test/workflow inventory, Python/bwrap/kernel/libseccomp matrix, portable & privileged baseline test capture, `PLANNING/ue_scc_1_0/UE_P0_BASELINE_REPORT.md`.

### [UE-P1] Phase 1 — Forensic Security Audit
- Depends on: `UE-P0`
- Workstreams A–E (`UE-1001`..`UE-1412`): Execution Engine, Linux Sandbox (`linux.py`), Resource Governance (`cgroups.py`), Capabilities & RPC, Audit & I/O Gateway.
- Deliverables: `UE_THREAT_MODEL.md`, `UE_SECURITY_GAP_REGISTER.md`, `UE_P1_FORENSIC_AUDIT_REPORT.md`.

### [UE-P2] Phase 2 — Core Security Remediation
- Depends on: `UE-P1`
- Workstreams `UE-R1`..`UE-R8` (`UE-2001`..`UE-2016`): Remediate all critical/high findings from `UE_SECURITY_GAP_REGISTER.md` without weakening fail-closed invariants.

### [UE-P3] Phase 3 — Adversarial Testing & Security Verification
- Depends on: `UE-P2`
- Categories A–E (`UE-3001`..`UE-3406`): Sandbox escapes, resource abuse, authorization abuse, RPC protocol abuse, persistence & crash recovery.
- Deliverable: `UE_ADVERSARIAL_TEST_REPORT.md`.

### [UE-P4] Phase 4 — Cross-Module Integration
- Depends on: `UE-P3`
- Tasks `UE-4001`..`UE-4011`: `UniGov -> UniExec`, `UniExec -> UniBus`, `UniExec -> UniMemory`, `UniExec -> UniSkill`, `UniExec -> UniWatch`, `UniExec -> UniVerify`, `Triad`, `Deliberation`.
- Deliverable: `UE_INTEGRATION_REPORT.md`.

### [UE-P5] Phase 5 — Reliability, Performance & Compatibility
- Depends on: `UE-P4`
- Tasks `UE-5001`..`UE-5015`: Execution latency, concurrent workloads, high-frequency RPC, cgroup cleanup under load, compatibility matrix.
- Deliverables: `UE_PERFORMANCE_REPORT.md`, `UE_COMPATIBILITY_MATRIX.md`.

### [UE-P6] Phase 6 — Independent Verification & Certification Evidence Package
- Depends on: `UE-P5`
- Tasks `UE-6001`..`UE-6010`: Independent verification subagent review (non-author), invariant matrix, residual risk register, certification manifest (`CERTIFIED` / `CONDITIONALLY_CERTIFIED` / `NOT_CERTIFIED` / `INSUFFICIENT_EVIDENCE`), awaiting Founder approval.
