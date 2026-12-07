# UNISKILL Lifecycle Contract (WS-04)

- **Implementation:** `packages/uniskill/src/uniskill/contracts/lifecycle.py`
- **States:** `DISCOVERED -> PARSED -> IDENTIFIED -> INTEGRITY_VERIFIED -> TRUST_VERIFIED -> DEPENDENCIES_RESOLVED -> COMPATIBILITY_TESTED -> GOVERNANCE_APPROVED -> AVAILABLE` (plus terminal `DEPRECATED` and `REVOKED`).
- **Enforcement:**
  - `SkillLifecycleMachine.transition()` validates `LEGAL_TRANSITIONS`, rejects skipped/illegal transitions (`LifecycleTransitionError`), enforces optimistic concurrency (`expected_version`, `LifecycleConcurrencyError`), and requires non-empty `evidence_ids` on all `GATED_EVIDENCE_TRANSITIONS`.
  - `GOVERNANCE_APPROVED` and `AVAILABLE` require an authoritative `GovernanceApprovalPort` returning a valid, non-expired `GovernanceApprovalDecision` (fail-closed if missing or denied).
  - `REVOKED` skills cannot transition via normal flow; `reactivate_from_revoked()` requires `human_approved=True` and returns only to `DISCOVERED`.
