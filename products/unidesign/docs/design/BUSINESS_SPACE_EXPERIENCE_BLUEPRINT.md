# UniDesign Business Space — Experience Blueprint

**Status:** Approved visual direction; detailed interaction blueprint for review.  
**Date:** 2026-12-23  
**Scope:** UniDesign showcase concept and reusable UDES experience grammar. This document specifies no changes to the original UniRetail project.

## 1. Product idea

The flagship should feel like one coherent place to understand work, choose what matters, and move into the next task. It should not feel like a conventional dashboard with a chatbot bolted onto the side.

The unifying concept is the **Intent Thread**: a user's goal remains legible as they move between the global command, workspace context, evidence, suggested next steps and the host app's actual task. This is a design model, not a new protocol or a claim of novelty. The host application continues to own business records, permissions and transactions.

The approved Business Space reference is the visual north star. Its exact information density and desktop composition are not mandatory on phone, tablet, or in other products.

## 2. Design principles for this surface

1. **Orient first:** show which product, workspace and task context the person is in.
2. **Make the next useful action easy to see:** the command surface can start a task, but must not displace the current work.
3. **Keep evidence near suggestions:** explain what a suggestion used, what it would change, and what remains under the user's control.
4. **Adapt around the task:** resize, reorder or collapse presentation while protecting task identity and entered work.
5. **Show intelligence at the moment of use:** keep the assistant available, but let its surface contract when it is irrelevant or competing for space.
6. **Use visual emphasis sparingly:** Warm Editorial is the base; semantic accents signal meaning, not decoration.
7. **Preserve an honest baseline:** core navigation and work remain usable when AI is unavailable, context is missing, or the device is offline.

### Candidate user jobs to validate

These are planning hypotheses, not confirmed user research findings. P2.0/P2.4 walkthroughs should validate or replace them before the layout is treated as a product requirement.

| Hypothesis | Job to be done | What a walkthrough must reveal |
|---|---|---|
| **Orient** | “When I open my workspace, help me understand where I am and whether anything needs attention.” | Can users identify product, workspace, freshness and highest-priority attention without scanning every region? |
| **Investigate** | “When something is flagged, help me understand the evidence and decide what to do.” | Can users distinguish an alert from a suggestion, inspect its evidence and dismiss it without losing their place? |
| **Plan and hand off** | “When I know what I need, help me prepare a safe next step and reach the host task with my context intact.” | Can users understand scope, review impact, complete the handoff and return without losing selection, draft or progress? |
| **Resume** | “When my screen or task changes, keep current work understandable and recoverable.” | Can users explain what changed, keep working, and restore a stable presentation? |
| **Find** | “When I know the task or product area, help me open it quickly from a global command.” | Can users tell search/navigation from a consequential command and reach the correct destination? |

## 3. Single-screen anatomy: desktop / expanded workspace

The screen is organized as six cooperating regions. They are logical roles; a product may change their exact placement when its task or platform requires it.

| Region | Job | Content and behavior |
|---|---|---|
| **A. Product frame** | Keep identity and location clear | Product/workspace identity, persistent destinations, active space, profile and global utilities. Navigation is stable across changes in density. |
| **B. Global command** | Start or find work | Search, command and task entry with clear scope. It distinguishes navigation/search from commands that can cause a consequential change. |
| **C. Orientation band** | Explain the current moment | Workspace title, time-sensitive context when useful, one sentence of status and a small number of contextual shortcuts. No decorative hero is required when it costs useful work area. |
| **D. Work canvas** | Show the user's current work | A product-configured overview: priority indicators, trend or record view, and attention items. The host chooses meaningful business content; UDES governs hierarchy and states. |
| **E. Intelligence companion** | Help interpret and plan | Ask / Plan / Run modes, scoped context, suggestions, evidence/provenance, proposed changes and a clear approval boundary. It may dock, collapse or become an entry point as width and task demand change. |
| **F. Space and adaptation cues** | Connect work across product areas and explain changes | Active spaces or destinations and a compact L0-L3 indicator. The indicator explains the current level and offers control; it must not become a second dashboard or imply capabilities that are not active. |

### Priority and visual hierarchy

- The work canvas receives the strongest visual weight. Product frame and command remain easy to find without competing with it.
- Show a small, ranked set of attention items. Provide a route to the full queue rather than compressing an unbounded list into the home surface.
- Use a single primary emphasis per region. KPI cards, charts, assistant suggestions and banners must not all shout at once.
- Place values and statuses close to their meaning. Trends need timeframe and comparison context; color alone cannot communicate status.
- Treat the landscape artwork and gradients in supplied references as optional brand expression. They may not reduce contrast, available workspace, or information clarity.

## 4. The Intent Thread interaction

The assistant surface follows the same work thread as the rest of the screen:

1. **Ask:** clarify intent or answer a question using only available, permitted context.
2. **Plan:** show a proposed sequence, scope, evidence used, expected effect and any uncertainty.
3. **Run:** ask the host to execute an approved operation. The host independently checks authorization and business rules; the interface cannot grant either.
4. **Return:** report what happened, link to host-confirmed results and preserve the user's place in the original work.

The `Run` handoff follows an explicit sequence: the UI sends a scoped intent/proposal reference; the host validates current business state and user permissions; the host presents or performs its own required confirmation; the host executes; then it returns an authoritative outcome identifier and status. UniDesign displays success only from that host-confirmed outcome. A proposal, UI confirmation, request acknowledgement or timeout is not evidence that a transaction succeeded.

For any consequential operation, the review surface must bind confirmation to the exact proposal: target, action summary, affected scope, proposal/version identifier, and expiry or freshness state. If the proposal changes, expires, is revoked, or host policy fails, invalidate the pending confirmation and require review again. The host owns idempotency and duplicate-request handling. On timeout or uncertain outcome, show “Status not confirmed” with a safe refresh/recovery route; never blindly repeat a potentially committed operation.

Changing mode does not silently submit, commit, pay, delete, reserve stock, change permissions or write business data. If a request is ambiguous or context is stale, ask or show a safe fallback instead of guessing.

Each suggestion should answer, in plain language: **Why am I seeing this? What information supports it? What will change? Who or what approves it? Can I dismiss or undo it?** Show only the answers relevant to the proposed action, without turning every suggestion into a verbose audit report.

## 5. Adaptation model on the screen

| Level | Visible effect | Required control |
|---|---|---|
| **L0 — Stable** | Predictable default layout and complete core workflow | Always available; no AI dependency |
| **L1 — Assistive** | Highlight, explain, or suggest a useful next step | User may open, dismiss or ignore; no hidden layout or data mutation |
| **L2 — Bounded adaptive** | Reorder, resize or change information density within configured limits | Explain the change, preserve task state, allow accept/reject and restore |
| **L3 — Composed** | Arrange approved components for a specific task from validated contracts | Host policy and authorization still govern actions; composition must have a safe fallback |

The visible level is a truthful statement of active behavior, not a marketing badge. The user can inspect why the experience changed and return to a stable presentation. Product permissions and business state are outside these levels.

The stable-presentation choice is explicit and product-configurable: default to **this session** until persistence is deliberately designed and consented to; provide a visible reset to the product's approved default. If a reflow fails, restore the previous layout and preserve focus/selection where supported, then explain what could not be retained. Never claim continuity for fields whose owner or storage mechanism cannot guarantee it.

## 6. Responsive translations

The six regions keep their meaning while their placement changes according to available width and task needs.

- **Expanded:** persistent navigation, flexible work canvas and optional docked intelligence companion.
- **Medium:** navigation rail or native equivalent; the companion can become a secondary pane or a deliberate overlay/entry point. Keep the main task legible.
- **Compact:** task-first single column, native-appropriate navigation, command access and a non-obstructive intelligence entry. Do not scale down the desktop grid or permanently pin a wide assistant column.
- **Foldable / resized window:** re-evaluate available content space and posture. Preserve the selected destination, task reference, draft, scroll position and progress where technically supported; disclose recovery if preservation fails.

The shell must not change business data to fit the screen. Critical actions remain reachable, labels remain understandable at larger text sizes, and reflow must not strand keyboard or assistive-technology focus.

### Continuity state classes

| State | Owner | Preservation rule |
|---|---|---|
| Selected destination, open panel, density preference | UniDesign presentation state | Save only within the declared session/persistence policy; restore stable IDs, not list positions. |
| Task/record reference | Host-issued opaque reference | Keep only the reference and allowed metadata in the experience layer; re-check host validity on resume. |
| Draft text or form values | Owning host workflow unless explicitly delegated | Do not copy sensitive values into assistant context or generic UniDesign persistence. If the host cannot restore it, warn before a transition that may discard it. |
| Scroll, focus and transient progress | UI/runtime state | Preserve across supported reflow and navigation; after process death, restore only if the platform and host contract support it. Focus must land on a meaningful surviving control. |
| Business, authorization and transaction state | Host services/security | Never infer, locally reconstruct or claim these as preserved by UniDesign. Refresh authoritative state after resume. |

Each field must declare capability as `preserved`, `best-effort`, or `not-preserved` for each transition class (resize, navigation, process recreation, host reload). Unsupported preservation must surface a recovery path, not silently drop work.

## 7. State and failure coverage

The blueprint must be rendered and reviewed in these situations before it can become an implementation-ready screen contract:

- Normal content with fresh context.
- Loading with stable geometry and clear progress.
- Empty first-use, no-results and genuinely-zero-data cases with distinct explanations.
- Partial data or stale context, with freshness and scope visible.
- Assistant unavailable while the base workspace remains usable.
- Offline, queued or sync-uncertain states without implying a transaction succeeded.
- Permission denied or action not allowed, with an honest next step.
- Recoverable error with retry and preserved user work.
- Large text, RTL/localized copy, reduced motion, keyboard and screen-reader navigation.

Only states relevant to the host product should be shown, but every supported flow needs explicit state behavior. “AI unavailable” must never look like “business data unavailable” unless that is also true.

## 8. Reusable rules for every Uni app

UDES carries the shared grammar: product frame, command entry, workspace orientation, work canvas, optional intelligence companion, adaptation explanation, semantic states, focus behavior and state-preserving reflow. A product adapter supplies its own destinations, objects, priorities, terminology, roles and actions.

Before adoption in another project, map the six regions to that product's real user jobs. Remove any region that does not help the work; do not invent an assistant panel, KPI row or business dashboard to satisfy visual sameness. The user asked for the same level of refinement and intelligence in every app, not the same screen in every app.

Contracts shared across Android, Web and Desktop must be platform-neutral in meaning: identity, semantics, state ownership, proposal scope, authorization boundary, adaptation policy, accessibility intent and version compatibility. Platform adapters may map those contracts to native navigation, focus, input and motion. If a capability is unsupported, the adapter must report that capability and fall back to a safe baseline; it cannot silently weaken accessibility, authorization or state-integrity guarantees. Each contract needs a semantic version and declared compatibility range before SDK release.

## 9. Review gates before implementation

The next design review should resolve these items using the single-screen reference and task walkthroughs:

1. Which two or three user jobs should the flagship surface make easiest?
2. Which attention items belong on the canvas and which belong behind a destination?
3. What context can the assistant see, and how is its scope shown to the user?
4. Which L2 changes are useful enough to demonstrate, and how does the user reverse them?
5. What content collapses first at medium and compact widths?
6. Can the hierarchy survive localization, large text, reduced motion and missing data?
7. Can a second product map to the same grammar without inheriting retail assumptions?

Evidence should include user-task walkthroughs, responsive screenshots, accessibility checks, state coverage and a second-domain mapping. A polished mockup alone is not evidence of usability or runtime safety.

| Review item | Artifact | Reviewer role | Pass condition |
|---|---|---|---|
| Validate candidate user jobs and rank attention content | Task walkthrough notes + prioritized job list | Product/UX | Walkthrough evidence supports the chosen hierarchy; unsupported assumptions are marked and removed or tested. |
| Confirm assistant context and approval boundary | Context/permission map + proposal confirmation example | Architecture/security | Every context source has an owner and permission; consequential Run requires host validation and exact-proposal confirmation. |
| Define adaptation/recovery behavior | L0–L3 transition table + continuity capability matrix | UX/accessibility + platform | Every supported transition declares preserved/best-effort/not-preserved fields, user control, reset and failure recovery. |
| Validate responsive layout and interaction | Annotated single-screen variants + task walkthroughs | Product design + Android | Core task remains reachable at compact/medium/expanded widths; no user work is silently discarded. |
| Validate accessibility/localization/resilience | State and accessibility checklist with screenshots/results | Accessibility/localization | Required states and semantics are reviewed at large text, RTL, reduced motion, offline and assistant-unavailable conditions. |
| Validate ecosystem portability | Second-domain mapping using UniDesign-local synthetic fixtures | Product architect | Shared contracts map cleanly; irrelevant regions are removed and no retail assumptions enter shared UDES. |

Numeric usability, latency and performance thresholds stay pending until the relevant baseline is measured and approved. The reviewers named above are roles, not claims that a person has completed review.

## 10. Boundary

This blueprint is a design-planning artifact. It does not authorize edits, tests or data access in the original UniRetail project. UniRetail-like examples used inside UniDesign must use synthetic fixtures and clearly labeled sample values.

