# UniDesign — Protocol Interoperability Review

**Research snapshot:** 2026-12-21  
**Status:** Initial comparison; protocol adoption decision remains open.

## 1. First principle: these protocols operate at different layers

Do not compare A2UI, AG-UI and MCP Apps as if they are interchangeable.

| Layer | Candidate | Primary responsibility | What UniDesign should investigate |
|---|---|---|---|
| Agent ↔ user-facing frontend | AG-UI | Event-based, bidirectional connection for agent state, UI intents, streaming, user interaction and interrupts | Whether it can carry UniDesign's experience lifecycle events and approval interruptions |
| Agent ↔ UI renderer | A2UI | Declarative, JSON-based UI description, component catalogs, data model and native rendering | Whether its catalogs and protocol can carry most of UniDesign's component composition needs |
| Agent ↔ tools/data | MCP | Tool and resource access to external systems and data | Use for capability discovery and tool access, not as a UI layout schema |
| Agent-provided embedded UI | MCP Apps | Interactive HTML UI resources rendered in a host-controlled sandbox | Use where rich web-only embedded apps are appropriate; assess limits for native cross-platform composition |
| Browser page ↔ agent tools | WebMCP (emerging) | Exposes website capabilities as structured tools to browser agents | Track standardization and browser support; not a replacement for a native UI renderer |

AG-UI documentation explicitly distinguishes its agent/frontend interaction protocol from A2UI's generative UI specification. A2UI itself documents transport bindings including AG-UI, A2A, MCP and WebSockets. These layers can be composed rather than selected as mutually exclusive alternatives.

## 2. A2UI — closest direct architectural overlap

The A2UI v1.0 specification describes:
- JSON message streams for creating, updating and deleting UI surfaces.
- Separate component and data-model updates.
- Component catalogs with JSON Schema contracts.
- Native renderer implementations using platform widgets.
- Data binding and user actions sent back to the agent.
- Bidirectional typed function-call messages in v1.0.
- Transport decoupling, with AG-UI, A2A and MCP bindings documented.

The A2UI project lists renderers for React, Lit, Angular, Flutter, SwiftUI and Jetpack Compose, among others. Its design is explicitly data-not-code: the agent describes a UI using a vocabulary constrained by the host catalog, rather than shipping arbitrary executable UI code.

### Critical version and maturity note

At this research snapshot:
- The A2UI website identifies v1.0 as the current specification, last updated 15 December 2026.
- Android's Jetpack Compose A2UI renderer documentation (last updated 1 December 2026) says that renderer currently supports protocol version 0.9.1.

This version skew matters. Do not infer that every renderer implements the newest protocol simply because the protocol specification is current. A proper feasibility spike must verify the exact AndroidX artifacts, supported catalog versions, API stability, migration plan and licence.

### What A2UI does not settle for UniDesign

A2UI provides a strong UI-description and rendering protocol, but UniDesign still needs to determine how the host application enforces:
- Which experience adaptations are permitted and at what risk level.
- Which actions require explicit user authorization.
- Separation between UI-local data binding and authoritative business/transaction state.
- Stable navigation and adaptation budgets.
- User preference, inference provenance and expiry.
- Explanation, reversal and audit requirements.
- Cross-product experience constitution and lifecycle-level outcome measurement.

These are potential integration responsibilities, not claims that A2UI is insecure or incapable. They must be verified against its complete implementation and host integration model.

## 3. AG-UI — complementary event transport

AG-UI describes itself as an open, lightweight, event-based protocol connecting agentic backends to user-facing applications. Its documented capabilities include streaming, multimodality, shared state, frontend tool calls, interrupts, sub-agent composition and custom events.

**Preliminary fit:** use AG-UI as a candidate agent-session/event transport, while A2UI (or another renderer contract) describes the UI surface. Keep the experience policy engine and business authorization in the host/runtime boundary.

## 4. MCP Apps — embedded web UI, not native UI composition

MCP Apps allow a server to provide interactive HTML resources rendered by a host in a sandboxed iframe. The host mediates communication and tool access.

**Preliminary fit:** useful for portable embedded web experiences such as dashboards, forms or rich visual tools in compatible MCP hosts. It is not a substitute for a native Compose/SwiftUI renderer or an app-wide adaptive design system.

## 5. Candidate stack to test

A plausible interoperability-first stack for a UniCortex proof of concept:

- **Intent and policy:** UniDesign-owned, deterministic host-side contracts.
- **Agent session/events:** AG-UI candidate.
- **UI surface description:** A2UI candidate, with a UniDesign-specific component catalog.
- **Tool access:** MCP where connected tools/data are needed.
- **Native rendering:** platform-owned Compose catalog and renderer.
- **Embedded rich web surface:** MCP Apps only when a sandboxed web view is the right fit.

This is a testable hypothesis, not an approved stack.

## 6. Required spike before choosing

Build one narrow workflow on Android/Jetpack Compose:
1. A static native baseline.
2. A2UI v0.9.1 using the Android renderer's documented supported version.
3. If practical, a separate protocol-version compatibility probe for A2UI v1.0.
4. AG-UI event transport only if streaming, interruption or shared agent state is needed.
5. A UniDesign host policy layer that validates adaptation proposals and independently authorizes business actions.

Measure:
- Protocol and renderer compatibility.
- Time-to-first-useful-render and update latency.
- Schema and catalog validation behaviour.
- Data binding and action/event semantics.
- Navigation continuity and fallback.
- Accessibility semantics and focus behaviour.
- Offline behaviour and failure recovery.
- Permission and transaction-state isolation.
- Upgrade and migration cost.

## 7. Recommendation

Do **not** create a new wire protocol or a broad custom Experience IR yet.

First test whether:
- A2UI can serve as the surface-description protocol.
- AG-UI can provide the agent-session transport when required.
- UniDesign can add a separate, compact **Experience Policy / Adaptation Contract** above them for user agency, risk, stability, explanation and audit.

If the spike reveals a concrete semantic gap, define the smallest extension or adapter necessary. Keep the protocol replaceable and versioned.

## 8. Sources

- A2UI v1.0 protocol specification: https://a2ui.org/specification/v1.0-a2ui/
- A2UI architecture overview: https://a2ui.org/concepts/overview/
- A2UI component catalogs: https://a2ui.org/concepts/catalogs/
- Android Jetpack Compose A2UI renderer: https://developer.android.com/develop/ui/compose/agentic
- AG-UI overview: https://docs.ag-ui.com/introduction
- MCP Apps overview: https://modelcontextprotocol.io/extensions/apps/overview
- W3C Generative UI Community Group: https://www.w3.org/community/gen-ui/

## 9. Limitations

This is a documentation-level comparison, not a source-code audit, threat assessment, benchmark or licence review. The A2UI and AG-UI project descriptions are primary project documentation; independent validation is still required. Protocol maturity and renderer support may change after this snapshot.
