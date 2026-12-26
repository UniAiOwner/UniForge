# UDES-REF-002 — UniDesign Business Space Visual Target v1.0

**Status:** User-approved direction; UniDesign-specific visual specification in progress.  
**Reference canvas:** 1672 × 941 px user-supplied UniRetail dashboard screenshot.  
**Active product:** UniDesign. The screenshot is a visual-quality/composition reference, not a UniRetail implementation request.

## 1. Purpose and scope

The target is a **UniDesign Adaptive Business Space** with the same refinement, useful density, layered hierarchy and visual finish as the supplied reference. Retain the reference's warm surfaces, category accents, balanced dashboard rows and persistent contextual intelligence area. Replace its retail-only content with UniDesign concepts: active product spaces, workspace health, pending reviews, experience proposals, adaptation levels and governed UniCortex assistance.

The uploaded image is retained as [`uniretail-dashboard-visual-target-v1.png`](reference-assets/uniretail-dashboard-visual-target-v1.png) in this UniDesign workspace. SHA-256: `a98a9b5e9e6fcab46dab1bad9af41dc542f8eae13792cd08bc11531b634c710f`. It remains a reference asset; no UniRetail source code, data, tests, services or devices were accessed or changed.

This document guides a desktop composition and later adaptive variants. It does not claim that pixels, tokens, font files, vector paths or effects can be recovered exactly from a raster. Mark values as measured, estimated, candidate or pending validation. The 1672 × 941 size is verified; internal region boundaries below are approximate.

## 2. Reference geometry — guidance, not fixed app dimensions

| Reference region | Approx. X / width | UniDesign role |
|---|---:|---|
| Left rail | 0–224 / 224 px | UniDesign identity, global navigation, active workspace |
| Main canvas | 224–1252 / 1028 px | Greeting, actions, overview, attention, product spaces and adaptation cues |
| Context pane | 1252–1672 / 420 px | UniCortex context for current workspace/task |

| Reference band | Approx. Y | UniDesign adaptation |
|---|---:|---|
| Global header | 0–65 px | Product/workspace breadcrumb, command/search, global utilities/profile |
| Greeting + quick actions | 70–229 px | Workspace orientation, status context and a few useful commands |
| Summary row | 238–345 px | Active spaces, open priorities, pending reviews, experience health (synthetic examples) |
| Work + attention | 354–582 px | Workspace pulse/quality trend beside ranked attention items |
| Product spaces | 590–722 px | UniRetail, UniMed, UniGuard, UniForge example spaces; synthetic reference only |
| Quick insights | 729–819 px | Concise evidence-linked workspace observations |
| Adaptation strip | 827–925 px | L0–L3 state, reason and stable-layout control |

These coordinates guide one expanded desktop mockup. They are not CSS pixels at an unspecified zoom, Compose dp, fixed pane widths or a universal layout. Capture comparisons must define viewport, DPR/density, OS/browser, font availability, zoom, theme and animation state.

## 3. UniDesign-specific screen anatomy

| Region | Content and behavior |
|---|---|
| **Canvas and identity** | Warm ivory/sand foundation, subtle peach ambient treatment, restrained contour illustration. Decorative art never carries required meaning. |
| **Global navigation** | Overview, Workspace, Apps, Intelligence, Knowledge, Automation, Reports and System; responsive native equivalents preserve stable destination identity. |
| **Global command** | Search/open a workspace or task; distinguish navigation/search from commands requiring approval. |
| **Orientation** | “Business Space”, active workspace, freshness/scope and a brief status line. No invented weather or business data. |
| **Quick actions** | Review priorities, open a product space, find a task, prepare a plan, refresh. Actions remain host-routed and permission-aware. |
| **Summary** | Synthetic examples such as active spaces, open priorities, pending approvals and experience health; clearly label illustrative data. |
| **Work canvas** | A compact workspace pulse/trend with timeframe and provenance, plus ranked attention rows with source and age. No retail sales/KPI assumptions. |
| **Active spaces** | Product-space tiles for UniRetail, UniMed, UniGuard and UniForge as showcase fixtures, not integrations. Each product keeps its own workflow. |
| **UniCortex context pane** | Same surface language and geometry as the workspace. Ask/Plan/Run remains the current UniDesign candidate; the reference image's Ask/Analyse/Plan naming is not adopted silently. Show evidence, proposal scope, approval and outcome state. |
| **Adaptive strip** | L0 Stable, L1 Assistive, L2 Bounded Adaptive and L3 Composed, with truthful state, “Why this changed” and “Keep stable”. |

The composition should feel as richly layered as the reference without cloning its retail content or turning every item into a card. Keep the canvas primary; let the intelligence pane visibly share the selected task's context.

## 4. Visual foundations

The reference's colors and effects are candidates to compare with UniDesign's canonical token registry. They are not a second token source.

| Candidate role | Reference-proposed value | Rule |
|---|---|---|
| Warm ivory | `#FFF8F4` | Compare with canonical canvas role and contrast. |
| Soft peach | `#FFE4D5` | Use for selected/soft emphasis, not all surfaces. |
| Uni purple | `#7C3AED` | Restrained intelligence/product cue; not the global primary action color. |
| Accent orange | `#F59E0B` | Map to approved attention/brand role only after semantic review. |
| Deep navy | `#172033` | Candidate text/ink role; verify contrast in both themes. |
| Soft border | `#E8E0EB` | Verify boundaries and non-text contrast. |
| Success / critical | `#16A34A` / `#DC4545` | Must map to existing semantic status roles, never color alone. |

Surface direction: selective warm translucency, shallow layered elevation and soft raised treatment only where interaction benefits. Avoid blanket blur/neumorphism. Candidate geometry is a coherent radius family (cards about 20 dp, large panes about 26 dp, actions 22–26 dp) and a 4 dp base rhythm; measure against existing tokens before freeze.

Use the existing Inter/Manrope direction where licensed and available, with deterministic fallback, clear numeric alignment, Hindi/English shaping, RTL and large-font behavior. Motion is purposeful and reduced-motion safe; durations/physics remain unvalidated.

## 5. Reusable component families

Candidate UniDesign contracts for this target: `MetricCard`, `ActionButton`, `InsightCard`, `ChartFrame`, `AttentionItem`, `WorkspaceTile`, `AssistantPanel`, `NavigationRail`, `BottomNavigation`, `AdaptiveGrid` and `QuickInsight`.

Components receive typed presentation state and emit user intents/events. They do not fetch host business data, implement permissions, own transactions or embed product rules. Each contract defines semantics, stable identity, states, layout constraints, accessibility/focus, adaptation capabilities, provenance and safe fallback. A reusable component is promoted only when cross-product reuse is demonstrated.

## 6. UniDesign cross-platform architecture direction

**One Universal Experience Standard → two native adapters → host-owned product systems.** UniDesign is the design/experience platform; it is not a retail business system and does not own shared product authentication, permissions, ledgers, persistence or transactions.

| Concern | UniDesign target |
|---|---|
| Web adapter | TypeScript 7.x + React; target stable TypeScript 7.1. Vite, CSS variables, state/query and test libraries require compatibility review. TS7 improves compiler/type tooling; it does not automatically improve browser rendering. |
| Android adapter | Kotlin + Jetpack Compose, with native navigation, touch, system back, haptics and accessibility behavior. |
| Shared UDES | Platform-neutral tokens, component semantics, layout/adaptation contracts, accessibility intent and versioned proposal/validation semantics. |
| Host boundary | Each consuming app owns its data, authentication, authorization, business rules, offline policy, API and transaction results. UniDesign consumes only explicitly supplied, permitted presentation context. |
| UniAER | Later adaptive runtime; separate from the P2 visual/component foundation and from host business services. |

The selected product direction is both Web and Android. The delivery order and detailed libraries remain subject to a UniDesign repository/toolchain compatibility review; no app migration or external product-repository audit is authorized by this spec.

## 7. Adaptation, state and quality rules

- Resolve layout from available window bounds, content constraints, posture and input; do not hardcode a phone/tablet/desktop device list.
- Compact uses task-first one-pane composition; medium may reveal a second pane; expanded may show related panes. Reflow, reveal and presentation changes must preserve the user's place in work where supported.
- User preference and host-supplied constraints outrank inferred context. A suggestion may explain or propose reordering; it cannot grant permission or mutate host data.
- Preserve task reference, selection, draft, focus, scroll and progress according to owner and transition-specific capability. Disclose recovery when preservation cannot be guaranteed.
- Cover loading, empty, stale, offline, error, permission-denied and assistant-unavailable states. Synthetic showcase values carry explicit provenance; no operation is presented as successful without host confirmation.
- Visual regression is separate from accessibility, functional, state-integrity and platform checks. Proposed SSIM `≥0.95`, 98% geometry alignment and 2–3 px tolerances are not gates until capture settings, masks, region weights and font/rendering tolerance are baselined. SSIM cannot prove interaction correctness.

## 8. UniDesign work sequence

| Phase | UniDesign deliverable | Evidence gate |
|---|---|---|
| U0 — Reference extraction | Layer/geometry map, asset provenance, component inventory, copy and uncertainty register | Every claim labelled measured/estimated/candidate; reference viewport reproducible. |
| U1 — Foundation | Canonical tokens, typography, shapes, surfaces, themes and motion | Token source of truth; contrast, scripts, scaling and reduced-motion review. |
| U2 — Components | Typed Web/Compose contracts and visual specimens | States, semantics, focus, responsive behavior and safe fallbacks reviewed. |
| U3 — Business Space showcase | High-density expanded workspace using synthetic Uni ecosystem examples | One-screen visual comparison to user reference; UniDesign-specific content and no external business integration. |
| U4 — Cross-platform adapters | React Web and Compose Android renderings | Same semantic contract, native behavior; compact/medium/expanded and input-mode evidence. |
| U5 — Intelligence interaction | UniCortex context/proposal/approval and return states | Labels and mode contract resolved; host boundary, stale context and failure behavior covered. |
| U6 — Qualification | Visual, functional, accessibility, resilience and performance evidence | Independent review; no phase completion from mockup quality alone. |

## 9. Open decisions

1. Exact token values, fonts, effects and component geometry after contrast and platform validation.
2. Web/Android implementation order and TypeScript 7.1 toolchain compatibility.
3. Which widget composition/personalization capabilities have enough user value to justify a registry or persistence layer.
4. Reference duplication: the asset index already lists a UniRetail desktop image at the same dimensions; identify whether it is the same source or a distinct image before treating both as separate baselines.

## 10. Out of scope

- Building or auditing UniRetail itself.
- Retail business domains, Firebase/Room data integration, finance/security rules specific to a host product, or production UniCortex tools.
- Treating the reference palette, library list, visual scores or effects as already validated.
- Claiming that a raster mockup proves responsive behavior, accessibility, real data, offline behavior or production readiness.

