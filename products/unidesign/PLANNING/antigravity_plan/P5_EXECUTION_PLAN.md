# UniDesign P5 — Platform SDKs Execution Plan

**Plan version:** 1.0.0  
**Phase:** P5 — Platform SDKs  
**Status:** P5 is CLOSED for Adapter-SDK Scope (`59/59` JVM/Robolectric, `14/14` pytest, `8/8` Web tests, strict `tsc --noEmit`). See [`P5_5_EXECUTION_HANDOFF.md`](P5_5_EXECUTION_HANDOFF.md), `docs/p5/independent-review.md`, and `docs/p5/p5-exit-report.md`.
**Governing references:** [Master Execution Blueprint](../../docs/plan/UNIDESIGN_MASTER_EXECUTION_BLUEPRINT.md), [Master DAG](../unidesign_master_dag.json), [P4 Exit Report](../../docs/p4/p4-exit-report.md).

---

## 1. Executive Objective

P5 packages UniDesign's P2 visual tokens/components, P3 declarative schemas, and P4 UniAER runtime into **versioned, single-source-of-truth Platform SDKs** starting with Android (`Kotlin / Jetpack Compose`) and Web (`TypeScript / React` contract & adapter), plus an explicit evidence-backed Desktop (`Compose Multiplatform / Rust WGPU`) feasibility decision (`P5.4`).

P5 must **not** modify `UniRetail`, `UniMed`, or any consuming product repository.

---

## 2. Work Breakdown Structure (`P5.0`–`P5.6`)

### P5.0 — Platform Matrix and Contract Freeze
- Freeze platform support matrix (`android_compose`, `web_react`, `desktop` pending P5.4 decision) and explicit capability-fallback rules (`L0` fallback whenever a platform lacks a declared capability).
- Deliverable: `docs/p5/platform-matrix-and-contract-freeze.md`.

### P5.1 — Shared Contract Distribution (Single Source of Truth) — VERIFIED
- Generate/verify bindings from the canonical component catalogue, finding-code definitions and `design/tokens/unidesign.tokens.json`.
- Deliverables: `tools/generate_shared_contracts.py`, `sdk/web/src/generated_contracts.ts`, `app/src/main/java/com/unidesign/sdk/android/GeneratedSharedContracts.kt`, and regeneration/token-value parity tests.

### P5.2 — Android Adapter SDK
- Package/expose clean Android SDK facade (`com.unidesign.sdk.android` or `UniDesignSdk.kt`) wrapping P2 tokens/components + P4 `UniAerEngine`, with lifecycle/accessibility/adapter unit tests.

### P5.3 — Web Adapter SDK (`TypeScript`)
- `sdk/web/` adapter package uses TypeScript 7.1, strict `tsc --noEmit`, Node tests and generated shared contracts. Current adapter/type-check evidence passes; browser rendering requires a consuming React host and is not claimed by this adapter-only SDK.

### P5.4 — Desktop Feasibility and Adapter Decision
- Evaluate Desktop (`Linux/JVM Compose Desktop` vs `Rust/WGPU`) against current product demand and maintenance cost; record an explicit **GO / NO-GO** decision with evidence (`docs/p5/desktop-feasibility-decision.md`).

### P5.5 — Cross-Platform Conformance (CLOSED)
- Run cross-platform conformance tests feeding identical raw P3 proposal fixtures through each declared validation/runtime boundary.
- Compare disposition, fallback, operation result, stable findings and continuity preservation. Adapter-only handoff tests are labelled separately from raw-validator parity.
- Completed per [`P5_5_EXECUTION_HANDOFF.md`](P5_5_EXECUTION_HANDOFF.md) with all valid and adversarial fixtures verified across Python, Web, and Android SDK boundaries.

### P5.6 — Developer Docs and SDK Release Candidate
- Keep developer/versioning docs current and publish the independent review and exit report only after P5.5 fixture evidence is complete. Do not mark P5 CLOSED while the DAG or review has open parity conditions.
