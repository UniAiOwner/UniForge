# UniDesign P5 — Platform SDKs Execution Plan

**Plan version:** 1.0.0  
**Phase:** P5 — Platform SDKs  
**Status:** Detailed execution plan; P4's Robolectric Compose gate and P5's Adapter-SDK conformance gates (`P5.0`–`P5.6`) are closed (`59/59` JVM/Robolectric, `14/14` pytest, `8/8` Web, strict `tsc --noEmit`).
**Governing references:** [Master Execution Blueprint](UNIDESIGN_MASTER_EXECUTION_BLUEPRINT.md), [Master DAG](../../PLANNING/unidesign_master_dag.json), [P4 Exit Report](../p4/p4-exit-report.md).

---

## 1. Executive Objective

P5 packages UniDesign's P2 visual tokens/components, P3 declarative schemas, and P4 UniAER runtime into **versioned, single-source-of-truth Platform SDKs** starting with Android (`Kotlin / Jetpack Compose`) and Web (`TypeScript / React` contract & adapter), plus an explicit evidence-backed Desktop (`Compose Multiplatform / Rust WGPU`) feasibility decision (`P5.4`).

P5 must **not** modify `UniRetail`, `UniMed`, or any consuming product repository.

---

## 2. Work Breakdown Structure (`P5.0`–`P5.6`)

### P5.0 — Platform Matrix and Contract Freeze
- Freeze platform support matrix (`android_compose`, `web_react`, `desktop` pending P5.4 decision) and explicit capability-fallback rules (`L0` fallback whenever a platform lacks a declared capability).
- Deliverable: `docs/p5/platform-matrix-and-contract-freeze.md`.

### P5.1 — Shared Contract Distribution (Single Source of Truth)
- Generate/verify shared semantic contract bindings directly from `specs/**/*.schema.json` and `design/tokens/unidesign.tokens.json` so Android and Web consume the same contract version (`0.1.0`) without manually divergent copies.
- Deliverable: `tools/generate_shared_contracts.py` + generated TypeScript and Kotlin bindings (`sdk/web/src/generated_contracts.ts`, `app/src/main/java/com/unidesign/sdk/android/GeneratedSharedContracts.kt`) + parity verification test.

### P5.2 — Android Adapter SDK
- Package/expose clean Android SDK facade (`com.unidesign.sdk.android` or `UniDesignSdk.kt`) wrapping P2 tokens/components + P4 `UniAerEngine`, with lifecycle/accessibility/adapter unit tests.

### P5.3 — Web Adapter SDK (`TypeScript`)
- Implement `sdk/web/` TypeScript package (`package.json`, `tsconfig.json`, `src/contracts.ts`, `src/adapter.ts`, `src/registry.ts`) with strict type-checking (`tsc --noEmit`) and Node/Vitest/Jest or native Node test runner tests proving identical `ACCEPT` / `REJECT` / `L0` fallback semantics.

### P5.4 — Desktop Feasibility and Adapter Decision
- Evaluate Desktop (`Linux/JVM Compose Desktop` vs `Rust/WGPU`) against current product demand and maintenance cost; record an explicit **GO / NO-GO** decision with evidence (`docs/p5/desktop-feasibility-decision.md`).

### P5.5 — Cross-Platform Conformance
- Run cross-platform conformance tests feeding identical P3 fixtures (`specs/fixtures/valid/`, `adversarial/`) through Python P3 validator, Android P4 Kotlin runtime, and Web TypeScript adapter, verifying identical dispositions and `L0` fallback behavior.

### P5.6 — Developer Docs and SDK Release Candidate
- Author SDK adoption/quickstart guide, semantic versioning & deprecation policy (`docs/p5/sdk-release-and-versioning.md`), independent P5 review (`docs/p5/independent-review.md`), and P5 exit report (`docs/p5/p5-exit-report.md`) for P6 handoff.
