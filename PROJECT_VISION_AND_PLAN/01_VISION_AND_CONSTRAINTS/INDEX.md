# 01_VISION_AND_CONSTRAINTS — Vision, Personas & Constitutional Hard Constraints
**Project:** UniForge  
**Architectural Layer:** `LAYER_1_DOMAIN`  
**Dimension Overview:** Core problem statement, target personas, non-goals, and non-negotiable architectural laws.

---

### Live Tasks in this Dimension
- [x] **M0-BASELINE** (`COMPLETED`): Verified Legacy & Production Core
- [x] **M0-BASE-PLATFORM** (`COMPLETED`): Application Foundation & Entry Points
- [x] **M0-BASE-DOM** (`COMPLETED`): Domain Core Models, Math & Rules
- [x] **M-BP-UNIMEMORY_2_0** (`COMPLETED`): Blueprint: UniMemory 2.0
- [x] **UM2-01** (`COMPLETED`): 01. Branch and baseline capture
- [x] **UM2-10** (`COMPLETED`): 10. Entity resolution
- [x] **UM2-12** (`COMPLETED`): 12. Graph caching and PPR
- [x] **UM2-16** (`COMPLETED`): 16. Retrieval candidate contracts
- [x] **UM2-17** (`COMPLETED`): 17. Ranking and score normalization
- [x] **UM2-18** (`COMPLETED`): 18. Cross-tier deduplication
- [x] **UM2-20** (`COMPLETED`): 20. Procedural memory schema and manager
- [x] **UM2-21** (`COMPLETED`): 21. Episodic recurrence engine
- [x] **UM2-23** (`COMPLETED`): 23. Consolidation engine
- [x] **UM2-24** (`COMPLETED`): 24. Forgetting and archival policies
- [ ] **M-BP-ISC_01_INTEGRATED_SYSTEM_CERTIFICATION** (`PENDING`): Blueprint: ISC-01 Integrated System Certification
- [x] **ISC-P3** (`COMPLETED`): P3. UniSkill + UniBus + UniWatch Integration
- [x] **ISC-P4** (`COMPLETED`): P4. UniVerify + Triad + Deliberation
- [x] **UE-P0** (`COMPLETED`): UE-SCC P0: Campaign Initialization & Repository Baseline
- [x] **UE-P1** (`COMPLETED`): UE-SCC P1: Forensic Security Audit (Workstreams A-E)
- [x] **UE-P2** (`COMPLETED`): UE-SCC P2: Core Security Remediation (UE-R1..R8)
- [x] **UE-P3** (`COMPLETED`): UE-SCC P3: Adversarial Testing & Security Verification
- [x] **UE-P4** (`COMPLETED`): UE-SCC P4: Cross-Module Integration (UniGov..Deliberation)
- [x] **UE-P5** (`COMPLETED`): UE-SCC P5: Reliability, Performance & Compatibility
- [x] **UE-P6** (`COMPLETED`): UE-SCC P6: Independent Verification & Certification Package
- [x] **UE11-T01** (`COMPLETED`): UE-SCC 1.1 UE11-T01 (audit)
- [x] **UE11-T02** (`COMPLETED`): UE-SCC 1.1 UE11-T02 (architecture_decision)
- [x] **UE11-T03** (`COMPLETED`): UE-SCC 1.1 UE11-T03 (architecture_decision)
- [x] **UE11-T04** (`COMPLETED`): UE-SCC 1.1 UE11-T04 (implementation)
- [x] **UE11-T05** (`COMPLETED`): UE-SCC 1.1 UE11-T05 (implementation)
- [x] **UE11-T06** (`COMPLETED`): UE-SCC 1.1 UE11-T06 (implementation)
- [x] **UE11-T07** (`COMPLETED`): UE-SCC 1.1 UE11-T07 (implementation)
- [x] **UE11-T08** (`COMPLETED`): UE-SCC 1.1 UE11-T08 (implementation)
- [x] **UE11-T09** (`COMPLETED`): UE-SCC 1.1 UE11-T09 (implementation)
- [x] **UE11-T10** (`COMPLETED`): UE-SCC 1.1 UE11-T10 (test)
- [x] **UE11-T11** (`COMPLETED`): UE-SCC 1.1 UE11-T11 (test)
- [x] **UE11-T12** (`COMPLETED`): UE-SCC 1.1 UE11-T12 (test)
- [x] **UE11-T13** (`COMPLETED`): UE-SCC 1.1 UE11-T13 (adversarial_test)
- [x] **UE11-T14** (`COMPLETED`): UE-SCC 1.1 UE11-T14 (integration)
- [x] **UE11-T15** (`COMPLETED`): UE-SCC 1.1 UE11-T15 (independent_review)
- [x] **UE11-T16** (`COMPLETED`): UE-SCC 1.1 UE11-T16 (certification)
- [x] **UE11-T17** (`COMPLETED`): UE-SCC 1.1 UE11-T17 (governance)
- [x] **UE11-T18** (`COMPLETED`): UE-SCC 1.1 UE11-T18 (human_approval)
- [x] **UF-REM-00** (`COMPLETED`): UniForge 2.0 Remediation & Independent Assurance Campaign
- [x] **UF-REM-S0** (`COMPLETED`): Stage 0: Fresh Forensic Baseline
- [x] **UF-REM-S1** (`COMPLETED`): Stage 1: CI & Test Infrastructure (F-01)
- [x] **UF-REM-S2** (`COMPLETED`): Stage 2: UniGov Hardening (F-03)
- [x] **UF-REM-S3** (`COMPLETED`): Stage 3: UniExec Security Assurance
- [x] **UF-REM-S4** (`COMPLETED`): Stage 4: UniMemory, UniSkill & UniVerify
- [x] **UF-REM-S5** (`COMPLETED`): Stage 5: UniBus & UniWatch Reliability
- [x] **UF-REM-S6** (`COMPLETED`): Stage 6: Triad & Deliberation Assurance (F-05)
- [x] **UF-REM-S7** (`COMPLETED`): Stage 7: Integration & Certification (F-04, F-06)
- [x] **UF-REM-S8** (`COMPLETED`): Stage 8: P12 Real APK Visual Validation (F-02)
- [x] **UF-REM-S0-T1** (`COMPLETED`): Capture HEAD, branches & CI run baseline
- [x] **UF-REM-S0-T2** (`COMPLETED`): Revalidate F-01..F-06 & Pillar Ownership Matrix
- [x] **UF-REM-S0-T3** (`COMPLETED`): Map P12 & cross-pillar Dependency DAG
- [x] **UF-REM-S1-T1** (`COMPLETED`): Audit pyproject.toml & CI workflow dependencies
- [x] **UF-REM-S1-T2** (`COMPLETED`): Add numpy & fix clean-room test collection
- [x] **UF-REM-S1-T3** (`COMPLETED`): Run full monorepo pytest + ruff gate
- [x] **UF-REM-S2-T1** (`COMPLETED`): Make UniGov sentinel fail-closed (F-03)
- [x] **UF-REM-S2-T2** (`COMPLETED`): Add UniGov approval bypass & fail-closed tests
- [x] **UF-REM-S2-T3** (`COMPLETED`): Certify Stage 2 UniGov governance gate
- [x] **UF-REM-S3-T1** (`COMPLETED`): Audit UniExec sandbox, RPC & capability bounds
- [x] **UF-REM-S3-T2** (`COMPLETED`): Add UniExec escape, symlink & revocation tests
- [x] **UF-REM-S3-T3** (`COMPLETED`): Certify Stage 3 UniExec security gate
- [x] **UF-REM-S4-T1** (`COMPLETED`): Verify UniMemory WAL concurrency & recovery
- [x] **UF-REM-S4-T2** (`COMPLETED`): Verify UniSkill trust, routing & cycle checks
- [x] **UF-REM-S4-T3** (`COMPLETED`): Verify UniVerify proof soundness & key gate
- [x] **UF-REM-S5-T1** (`COMPLETED`): Verify UniBus UDS IPC, leases & delivery
- [x] **UF-REM-S5-T2** (`COMPLETED`): Verify UniWatch inotify/polling & diff tracker
- [x] **UF-REM-S5-T3** (`COMPLETED`): Certify Stage 5 UniBus & UniWatch gate
- [x] **UF-REM-S6-T1** (`COMPLETED`): Expand Sovereign Triad runtime & adversarial tests
- [x] **UF-REM-S6-T2** (`COMPLETED`): Expand Deliberation MCTS reproducibility tests
- [x] **UF-REM-S6-T3** (`COMPLETED`): Certify Stage 6 Triad & Deliberation gate
- [x] **UF-REM-S7-T1** (`COMPLETED`): Persist IntegrationOrchestrator idempotency (F-04)
- [x] **UF-REM-S7-T2** (`COMPLETED`): Run full adversarial & cross-pillar regression
- [x] **UF-REM-S7-T3** (`COMPLETED`): Refresh HEAD certification baseline (F-06)
- [x] **UF-REM-S8-T1** (`COMPLETED`): Isolate P12 synthetic preview to test mode (F-02)
- [x] **UF-REM-S8-T2** (`COMPLETED`): Wire Gradle APK -> adb screencap -> P11 loop
- [x] **UF-REM-S8-T3** (`COMPLETED`): Execute live APK visual QA & certify P12
- [ ] **UF-MA-00** (`IN_PROGRESS`): UF-MOTE-ADAPT-01: Mote-Inspired Governed Agent Intelligence
- [x] **UF-MA-P0** (`COMPLETED`): Phase 0: Local Ground-Truth Verification
- [x] **UF-MA-01** (`COMPLETED`): UF-MA-01: Governance Approval Integrity (P0)

### Locked Project Constraints
- Adapter-applied metadata must reflect actual applied Robolectric configurations; environment variables alone cannot serve as proof.
- Constitutional Law-000: Zero Shortcuts, Zero @Suppress allowed.
- Do not edit UniRetail or any target product's business or UI implementation; isolate work to UniForge Screen Studio and a test adapter.
- Do not update golden images or baselines as an unintended side effect.
- Do not upgrade or mutate the target Android project toolchain to match the static reference lane (Kotlin 2.5.0, AGP 9.4.0, Gradle 9.6, JDK 17, Compose BOM 2026.09.00, compileSdk 37).
- No emulator installation or booting and no physical phone requirement for host renderer core acceptance.
- Preserve all unrelated dirty files and uncommitted changes without resetting, checking out, or cleaning.
- Real capture must be routed through Roborazzi and Robolectric; synthetic wireframes are strictly explicit and cannot satisfy real-render gates.
- Scope Freeze: Keep UniVerify 2.0 scope frozen at UV-C5 (only C4-AC-03 prod key awaits explicit authorization); reject unapproved speculative subsystems or scope expansion.
- Universal Portability: Zero hardcoded project paths; dynamic relative workspace resolution.

### Modular Specifications in this Dimension
- [01_Core_Vision_and_Product_Philosophy.md](./01_Core_Vision_and_Product_Philosophy.md): Core Vision, Operating Philosophy & Continuity Layer
- [02_User_Personas_and_Shopfront_Reality.md](./02_User_Personas_and_Shopfront_Reality.md): User Personas, Shopfront Realities & Ground Constraints
- [03_Constitutional_Invariants_and_Laws.md](./03_Constitutional_Invariants_and_Laws.md): Constitutional Laws, Strict Engineering Rules & Invariants
- [04_System_Boundaries_and_Non_Goals.md](./04_System_Boundaries_and_Non_Goals.md): System Boundaries, Scope Limits & Explicit Non-Goals
