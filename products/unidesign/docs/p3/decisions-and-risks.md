# P3.0 — Architecture Decision & Risk Register

**Phase:** P3.0 (Requirements Reconciliation and Threat Model)  
**Date:** 2026-12-23

---

## 1. Architecture Decision Register (P3.0.6)

| ADR ID | Decision | Rationale | Status |
|---|---|---|---|
| `P3-ADR-01` | **Language-neutral JSON Schemas (`specs/`) + deterministic Kotlin/Python-compatible validation contracts** | Keeps P3 intelligence contracts independent of any single model provider, UI framework, or Gradle module extraction (`P3_EXECUTION_PLAN.md §7`). | Accepted |
| `P3-ADR-02` | **No bespoke Experience IR before P3.4 gap analysis** | Prevents speculative abstraction (`P3-INV` & `P3.4.6–7`). Existing declarative JSON proposal schemas will be evaluated first. | Accepted |
| `P3-ADR-03` | **Opaque `task_reference` for Continuity** | Preserves user task context across `L0`–`L2` presentation changes without copying host-owned business data into UniDesign. | Accepted |
| `P3-ADR-04` | **Fail-closed `L0` fallback on any validator error or unknown major version** | Guarantees P3 never degrades usability or safety when inputs are malformed, stale, or unsupported. | Accepted |

---

## 2. Active Risk Register & Unresolved Assumptions

| Risk / Assumption | Impact | Mitigation / Next Verification |
|---|---|---|
| **P2 Medium/Expanded visual comparison was verified via Compose tests rather than tablet hardware** | Medium | Re-verify on tablet/desktop Screen Studio target when P5 adapters are built; P2 core contracts are sound. |
| **Schema vs JVM/Kotlin validator parity** | Medium | P3.5 will validate the exact JSON Schema corpus (`specs/fixtures/valid`, `invalid`, `adversarial`) against the deterministic validator implementation. |
| **Cross-domain leakage into core contracts** | High | P3.7 enforces two distinct synthetic domain fixtures (retail-shaped and non-retail) with zero `UniRetail`/`UniMed` imports. |
