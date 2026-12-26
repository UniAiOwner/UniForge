# UE11 Certification & Release Governance Plan

## 1. Certification Gates (`UE11-G0` – `UE11-G5`)
- **`UE11-G0` (Baseline Accepted):** Master SHA (`1402730`), PR #6 history, source/test inventory reconciled.
- **`UE11-G1` (Architecture Accepted):** `UE11-T02` (ADR-01) and `UE11-T03` (ADR-02) ratified, file ownership conflict-free, DAG acyclic.
- **`UE11-G2` (Implementation Accepted):** `UE11-T04`..`T09` complete, unit/regression suites pass, invariants intact, zero unauthorized file changes.
- **`UE11-G3` (Adversarial Verification Accepted):** `ADV-11-01`..`16` pass; skipped portable tests never counted as passed.
- **`UE11-G4` (Integration Accepted):** `UniGov`, `UniBus`, `UniSkill`, `UniWatch`, `UniVerify`, `Triad` integration verified (`UE11-T14`).
- **`UE11-G5` (Certification Accepted):** Independent `UniVerify` report, exact commit SHA provenance, residual risk register, and Founder approval (`UE11-T18`).

## 2. Certification Status Criteria
- **`CERTIFIED`:** `UE11-G0`..`G5` satisfied, portable + privileged Linux CI green on final SHA, zero open P1/P2 threads, human approved.
- **`CONDITIONALLY_CERTIFIED`:** Portable CI green + independent review passed, but privileged Linux run or non-critical exception awaits external runner/sign-off.
- **`NOT_CERTIFIED`:** Any mandatory invariant or adversarial test fails.
- **`INSUFFICIENT_EVIDENCE`:** Missing commit provenance, unverified skips counted as passes, or missing independent review.

## 3. Release Governance Recommendations (`UE11-010`)
- Enable GitHub branch protection on `master` requiring `UniForge Monorepo CI` + `UniExec 2.0 checks`, >=1 `APPROVED` review, and all `P1`/`P2` conversation threads resolved before merge.
