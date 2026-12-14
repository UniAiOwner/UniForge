# UF-MOTE-ADAPT-01 — WP-4 Scope & Dependency Package (Stage S2 Discovery)

**Status:** `READY_FOR_AUTHORIZATION` (`WP-4` remains **LOCKED**; zero WP-4 code edits performed)  
**Parent Workstream:** `UF-MA-02 — Unified Learning Lifecycle`

---

## 1. Purpose of WP-4

WP-4 completes end-to-end **Observability, Lifecycle Auditing, CLI/Runtime Integration, and Acceptance Certification** for `UF-MA-02` once `WP-3 P4–P8` close.

## 2. Prerequisites (Must Be Satisfied Before Unlocking WP-4)

1. `UF-MA-02 / WP-3 / P4–P8` completed and certified (cross-component compatibility, security review, static bypass closure, and WP-3 final certification).
2. `UF-MA-01` (`COMPLETED`) and `UF-MA-04` (`COMPLETED`) contracts preserved.

## 3. Proposed WP-4 Scope

1. **Unified Learning Lifecycle Audit & Inspection:**
   - Read-only CLI/API inspection of `skill_learning_proposals`, `skill_promotion_journal`, `skill_version_history`, `skill_env_sync_status`, and `skill_quarantine_state` in `.unigov/state.db`.
2. **End-to-End Governed Workflow Integration Tests:**
   - Full lifecycle simulation: `Observation` -> `LearningProposal` (`WP-1`) -> `UniVerify` artifact verification (`UF-MA-04`) -> `UniGov` authorization (`UF-MA-01`) -> `DurablePromotionEngine` promotion & rollback (`WP-2`) -> `request_environment_sync` (`WP-3 P3`).
3. **Quarantine & Recovery Operational Runbook:**
   - Verified operator procedures for inspecting quarantined skills, re-running `reconcile_incomplete_promotions()`, and auditing `drift_alerts` from Sentinel.
4. **UF-MA-02 Final Acceptance Gate:**
   - Independent verification checklist to transition `UF-MA-02` from `IN_PROGRESS` to `COMPLETED` (carrying forward the documented MA-01 human authentication residual risk).
