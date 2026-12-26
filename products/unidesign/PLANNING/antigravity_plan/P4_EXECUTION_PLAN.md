# UniDesign P4 — UniAER Adaptive Runtime Execution Plan

**Plan version:** 1.0.0  
**Phase:** P4 — UniAER Adaptive Runtime  
**Status:** Detailed execution plan; P3 is CLOSED (`docs/p3/p3-exit-report.md`, `10/10` conformance tests, `9/4/4` fixtures).  
**Governing references:** [Master Execution Blueprint](../../docs/plan/UNIDESIGN_MASTER_EXECUTION_BLUEPRINT.md), [Master DAG](../unidesign_master_dag.json), [P3 Execution Plan](../../docs/plan/P3_EXECUTION_PLAN.md), [P3 Exit Report](../../docs/p3/p3-exit-report.md).

---

## 1. Executive Objective

P4 implements **UniAER (UniDesign Adaptive Experience Runtime)** inside `UniDesign`: the deterministic, fail-closed Kotlin/Compose runtime that consumes P3-validated `ValidationReport` (`ACCEPT` / `ACCEPT_WITH_RESTRICTIONS` + `normalized_operations`), binds them to fresh host context and trusted P2/P3 components, suppresses layout oscillation/thrash, coordinates host-owned authorization, renders bounded adaptations safely, and guarantees instant, lossless `L0` rollback.

P4 must **not** connect to `UniRetail`, `UniMed`, or any production product repository. All runtime verification uses UniDesign-local synthetic fixtures and the `app/` (`com.unidesign.showcase`) showcase harness.

---

## 2. Scope Boundaries

### In Scope
- Kotlin runtime contracts (`UniAerEngine`, `ComponentRegistry`, `ContextBinder`, `StabilityController`, `AuthorizationGateway`, `SafeAdaptiveRenderer`, `ExperienceStateStore`, `TelemetrySink`).
- Deterministic loading and enforcement of `specs/catalogue/p2_component_catalogue.json` and P3 `ValidationReport` / `normalized_operations`.
- Layout stability / anti-thrash controller (cooldown, hysteresis, deterministic tie-breaking).
- Protected presentation state preservation (`task_reference`, user-entered draft, scroll/selection progress) across `L0 <-> L1 <-> L2` transitions and rollback.
- Lifecycle event emission (`proposed`, `approved`, `rendered`, `failed`, `reverted`, `host_confirmed`).
- JVM unit tests + Compose instrumentation/UI tests in `app/src/test` and `app/src/androidTest`.

### Explicitly Out of Scope
- Modifying `UniRetail`, `UniMed`, or any consuming app.
- LLM inference, prompt orchestration, or autonomous background mutations outside validated `normalized_operations`.
- Host business-state persistence, payment/inventory mutations, or granting host permissions.
- Multi-platform Web/Desktop SDK packaging (P5).

---

## 3. Non-Negotiable P4 Runtime Invariants

1. **Zero unvalidated execution (`P4-INV-01`):** UniAER only admits `ValidationReport` with `disposition in {ACCEPT, ACCEPT_WITH_RESTRICTIONS}` and valid `normalized_operations`.
2. **Fail-closed to `L0` (`P4-INV-02`):** Any registry mismatch, stale context, render exception, or unknown operation immediately retains/restores `L0` without losing user draft or `task_reference`.
3. **Anti-thrash determinism (`P4-INV-03`):** Identical inputs and policy produce identical rendered state; rapid/reordered signals cannot cause layout oscillation.
4. **Host authority (`P4-INV-04`):** Consequential actions require host-owned `confirmation_envelope` matching exact `(proposal_id, proposal_version, target_scope)`; any mutation invalidates confirmation.
5. **Rollback isolation (`P4-INV-05`):** Reverting an adaptation restores `L0` presentation state only; it never rewinds or mutates host business transactions.
6. **Zero `@Suppress` & Law-000 (`P4-INV-06`):** All Kotlin code compiles cleanly with zero `@Suppress` annotations, zero regex/mock shortcuts, and real unit/Compose test evidence.

---

## 4. Work Breakdown Structure (`P4.0`–`P4.8`)

### P4.0 — Runtime Contract and Threat Review
- Freeze Kotlin runtime I/O models (`RuntimeInput`, `RuntimeState`, `RuntimeDecision`, `RuntimeEvent`), thread-safety/concurrency model (single-writer state reducer), failure taxonomy, and trust boundaries (`TB-R1`, `TB-R2`).
- Deliverable: `docs/p4/runtime-architecture-and-threat-model.md`.

### P4.1 — Trusted Registry and Version Resolution
- Implement `TrustedComponentRegistry` loading `p2_component_catalogue.json` + P2 Compose component bindings; verify `schema_version`, `contract_version`, `shared_conformance_evidenced`, and `platform_support`.
- Unknown, deprecated, or incompatible entries fail closed to `L0` with structured diagnostics.

### P4.2 — Intent and Context Binding
- Implement `ContextBindingService`: bind `Intent.task_reference` and `ContextSignal` freshness (`expires_at`, `context_revision`), reject stale/mismatched/opted-out context before admission.

### P4.3 — Plan Admission and Stability Controller
- Implement `AdmissionAndStabilityController`: admit only P3 `ACCEPT` / `ACCEPT_WITH_RESTRICTIONS` reports, enforce cooldown/hysteresis to suppress oscillation, and resolve competing adaptations deterministically.

### P4.4 — Host Authorization Gateway Integration
- Implement `HostAuthorizationGateway` interface + synthetic test double: bind `confirmation_envelope` to exact `(proposal_id, version, target_scope, expires_at)`; invalidate on any proposal edit or expiry; keep `host_confirmed` strictly host-issued.

### P4.5 — Safe Renderer and Compose Composition
- Implement `SafeAdaptiveRenderer` mapping allow-listed `normalized_operations` (`prioritize`, `group`, `expand`, `collapse`, `annotate`, `density`, `variant`) onto registered P2 components (`UniPanel`, `UniMetricCard`, `UniAttentionItem`, `UniDataRow`, `UniActionButton`, `UniStatusBadge`, `ContinuitySurface`) with `L0` error boundary.

### P4.6 — Experience State, Continuity and Rollback
- Implement `ExperienceStateStore`: preserve `task_reference`, user-entered drafts, and scroll/selection continuity across `L0 <-> L1 <-> L2` transitions; one-tap deterministic `L0` revert that never touches host transactions.

### P4.7 — Explanation, Telemetry and Outcome Events
- Implement `RuntimeEventBus` & explanation adapter emitting distinct typed events (`proposed`, `approved`, `rendered`, `failed`, `reverted`, `host_confirmed`) with privacy-minimized references.

### P4.8 — Runtime Assurance and Phase Review
- Full JVM unit test suite (`./gradlew testDebugUnitTest --rerun-tasks`) + Compose UI tests (`connectedDebugAndroidTest` if device attached, or Robolectric/JVM Compose tests), `git diff --check`, independent P4 security/architecture review, and `P4 -> P5` handoff report (`docs/p4/p4-exit-report.md`).

---

## 5. Definition of Done
P4 is complete only when:
1. All 9 sub-phases (`P4.0`–`P4.8`) have concrete Kotlin implementations, docs, and tests.
2. `./gradlew testDebugUnitTest --rerun-tasks` and `:app:compileDebugAndroidTestKotlin` pass with 0 failures and 0 `@Suppress`.
3. `tools/validate_p3_schemas.py`, `tools/test_p3_conformance.py`, and `tools/validate_design_tokens.py` continue to pass with 0 regressions.
4. `docs/p4/p4-exit-report.md`, `dev_logs.txt`, and `PLANNING/unidesign_master_dag.json` record exact empirical test counts and remaining limitations.
