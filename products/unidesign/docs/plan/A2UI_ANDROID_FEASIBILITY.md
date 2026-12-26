# UniDesign — A2UI Android / Jetpack Compose Feasibility Assessment

**Research snapshot:** 2026-12-21  
**Status:** Documentation-level technical assessment; no dependency adopted and no code spike run.

## Executive finding

A2UI is not merely a conceptual competitor. AndroidX now publishes a Jetpack Compose renderer with native component catalogs, reactive state integration, schema validation and test APIs. It is the leading candidate for UniDesign's first Android surface-description experiment.

However, the Android renderer is still **1.0.0-alpha03** and its official Compose documentation says it currently supports **A2UI protocol v0.9.1**, while the A2UI project exposes a v1.0 specification. This is a concrete compatibility and API-maturity constraint. UniDesign should test the published Android implementation rather than assume protocol parity or production stability.

## 1. Verified implementation facts

### AndroidX artifacts

The AndroidX release page lists the latest release as **1.0.0-alpha03**, dated **2 December 2026**:
https://developer.android.com/jetpack/androidx/releases/a2ui-compose

Artifacts listed by the release documentation:
- `androidx.a2ui.compose:compose-runtime:1.0.0-alpha03`
- `androidx.a2ui.compose:compose-ui:1.0.0-alpha03`
- `androidx.a2ui.compose:compose-ui-testing:1.0.0-alpha03`
- `androidx.a2ui.compose:compose-ui-tooling-preview:1.0.0-alpha03`

The release history records public API changes between alpha01, alpha02 and alpha03, including catalog definitions, message processor APIs and property naming. That is normal for alpha software, but it creates migration risk for a design system that would depend on it.

### Protocol support

Android's renderer documentation explicitly states that the Compose renderer currently supports **A2UI v0.9.1**:
https://developer.android.com/develop/ui/compose/agentic

Do not treat the protocol website's v1.0 release as proof that the AndroidX renderer already supports v1.0.

### Renderer and catalog model

The Android documentation confirms:
- A2UI messages are parsed and processed into a native Compose representation.
- Compose Snapshot state supports fine-grained reactivity for agent updates and user interactions.
- Catalogs declare available components, property schemas and local client functions.
- Custom catalog components map typed properties to native Compose content.
- The host can use the standard Basic Catalog, a custom catalog, or a hybrid catalog.
- The renderer exposes testing APIs and component readiness/loading support.
- The AndroidX core is design-system agnostic; Material 3 is an optional catalog implementation.

Sources:
- https://developer.android.com/develop/ui/compose/agentic
- https://developer.android.com/develop/ui/compose/agentic/manage-catalogs
- https://developer.android.com/develop/ui/compose/agentic/render-surfaces
- https://developer.android.com/reference/kotlin/androidx/a2ui/compose/ui/A2uiComponent

### Licensing

The A2UI GitHub repository describes the project as Apache 2.0:
https://github.com/a2ui-project/a2ui

This is a project-level licence observation, not a completed legal review of every transitive dependency, generated artifact or AndroidX distribution condition.

## 2. What this changes in UniDesign's architecture

The current proposal for a typed UI description, approved component catalog, native renderer and reactive bindings overlaps substantially with A2UI. A custom wire protocol or general-purpose Experience IR is not justified at this stage.

A more defensible boundary to investigate:

- **A2UI:** surface description, component composition, catalog negotiation and UI-level data binding.
- **UniDesign host policy:** allowed adaptation classes, user autonomy preferences, stability budgets, explanation, reversibility and audit.
- **Application domain layer:** authoritative business state and workflow invariants.
- **Authorization / transaction layer:** independently authorizes consequential actions; never delegated to a UI protocol or model.
- **Compose renderer:** deterministic native rendering of validated, host-approved component descriptions.

Important: A2UI data binding and user-action callbacks are UI interaction mechanisms. They do not, by themselves, prove that the host's business authorization or transaction boundaries are correctly enforced. The application must enforce those independently.

## 3. Technical risks to verify

1. **Protocol skew:** v0.9.1 renderer vs v1.0 protocol; identify unsupported message types and migration costs.
2. **Alpha API churn:** inspect public API changes and lock exact dependency versions for experiments.
3. **Catalog expressiveness:** determine whether UniDesign's semantic components and interaction patterns fit custom/hybrid catalogs without forking.
4. **State isolation:** prove UI-local model updates cannot mutate authoritative domain or transaction state without explicit application commands.
5. **Action authorization:** ensure catalog functions call host-owned use cases that enforce permissions and confirmation.
6. **Accessibility:** inspect semantic tree, labels, roles, focus order, dynamic announcements, text scaling and keyboard/switch operation.
7. **Focus and navigation continuity:** test progressive rendering and structural changes while preserving focus and user location.
8. **Offline and fallback:** verify the app can render a deterministic local baseline when agent, network or remote state is unavailable.
9. **Resource and latency:** measure parse, validation, first render, streaming updates, memory and recomposition costs.
10. **Security and input validation:** test malformed payloads, unknown components, oversized trees, untrusted URLs, invalid bindings and replayed actions.
11. **Versioning:** test simultaneous catalog versions and compatibility negotiation.
12. **Licensing and supply chain:** verify AndroidX/A2UI licences, notices, dependencies and release provenance before adoption.

## 4. Recommended experiment — no production dependency yet

Build a small isolated Android sample, not a production product integration.

### Scenario

A simple read-only "work queue" experience with:
- A stable list baseline.
- A user-invoked focus mode that groups items by task relevance.
- A dismissible explanation of why the grouping changed.
- An undo/revert control.
- No write, submit, payment or permission-changing action.

### Comparison arms

A. Static native Compose implementation.  
B. A2UI v0.9.1 using the AndroidX renderer and a small custom catalog.  
C. A2UI plus a thin UniDesign host policy/adaptation layer.

Do not add AG-UI unless streaming, interruption or shared agent-session state is required by the test. Avoid adding another protocol variable before the renderer and policy boundary are understood.

### Required tests

- Exact protocol and catalog compatibility.
- Schema rejection and unknown-component handling.
- Stable IDs and state preservation through updates.
- Focus and accessibility semantics before and after adaptation.
- Undo and stable-baseline recovery.
- UI state vs domain state vs authorization vs transaction isolation.
- Offline and agent-failure fallback.
- First-render and update latency.
- Task completion, errors, comprehension and perceived control.

### Exit criteria

No numeric threshold is set in advance. First collect baseline measurements and define thresholds from observed user and system performance. A2UI should be adopted only if it materially reduces implementation burden without compromising the host's policy, accessibility, state-isolation and fallback requirements.

## 5. Decision

**Recommendation: proceed to a bounded compatibility spike, not production adoption.**

- Keep A2UI as the leading Android protocol candidate.
- Keep UniDesign's host policy/adaptation contract separate and protocol-neutral.
- Do not create a broad custom Experience IR yet.
- Pin the AndroidX alpha artifact versions in the isolated spike only.
- Record any unsupported semantics as evidence before proposing an extension or adapter.

## 6. Sources

- A2UI repository: https://github.com/a2ui-project/a2ui
- AndroidX A2UI Compose release notes: https://developer.android.com/jetpack/androidx/releases/a2ui-compose
- Android Compose A2UI renderer: https://developer.android.com/develop/ui/compose/agentic
- Catalog authoring: https://developer.android.com/develop/ui/compose/agentic/manage-catalogs
- Surface rendering: https://developer.android.com/develop/ui/compose/agentic/render-surfaces
- A2uiComponent API: https://developer.android.com/reference/kotlin/androidx/a2ui/compose/ui/A2uiComponent
- A2UI v1.0 specification: https://a2ui.org/specification/v1.0-a2ui/

## 7. Limitations

This assessment uses current official documentation and release notes. It is not a source-code audit, hands-on compatibility test, benchmark, security review or legal opinion. No AndroidX dependency has been added to UniDesign or UniForge.
