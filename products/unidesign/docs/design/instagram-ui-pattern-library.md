# UniDesign & UniAI Ecosystem — Complete UI Knowledge Master List

> **Compiled by:** Multi-Agent UI Swarm (`ui-design-system` Visual & Surface Specialist, `ux-research` UX & Signal Triage Specialist, `kotlin-android` Compose & Web Implementation Specialist)
> **Source Corpus:** 100 saved posts from `@unitech.mobile` → `UI Designing` collection (`#1`–`#100`, inspected visually via lightweight contact sheets) + `UniDesign/docs/design/` contracts (`UNIDESIGN_TOKEN_SYSTEM.md`, `UNIDESIGN_COMPONENT_CONTRACTS.md`, `UNIVERSAL_APP_SHELL.md`, `UNIDESIGN_BUSINESS_SPACE_VISUAL_TARGET.md`).

---

## Executive Synthesis: Core Design Law

1. **Warm Editorial + 60-30-10 (`#47`, `#84`, `#100`)**: Base canvas stays warm porcelain/linen (`60%`), secondary structures in warm sand/espresso (`30%`), and high-contrast Terracotta/Coral (`10%`) strictly for primary focus & semantic signals. Tint all neutral grays (`4%–9%` warm/brand undertone) — never use dead achromatic gray.
2. **Signal Triage Over Raw Noise (`#7 Dichro`, `#99 MiseFlow`, `#21`, `#37`)**: Compress raw operational alerts into *"N items need you"* with deadline-countdown badges — never dump unfiltered telemetry on operators.
3. **Calm, Non-Blocking AI Feedback (`#52`, `#75`, `#85`)**: Replace generic spinners (`710ms` perceived) with Warm Sand skeletons (`380ms` perceived) and collapse decorative AI states into 4 deterministic Intent Thread phases (`Parsing`, `CheckingEvidence`, `DraftingPlan`, `AwaitingApproval`).
4. **Hard Accessibility & Layout Invariants (`#60` + UniDesign Contracts)**: Every interactive target `>= 48dp × 48dp`, WCAG `>= 4.5:1` contrast (filled `status` + `onStatus` pills only — never `alpha=0.14f` translucent pills), and `Modifier.weight(1f, fill=false)` on flexible row text.

---

## Part 1 — Color Systems & Palettes (Visual & Surface Specialist)

| # | Handle | URL | Core Visual Rule | Verdict (Warm Editorial) |
| :--- | :--- | :--- | :--- | :--- |
| **#40** | `@leroysamuel_` | https://www.instagram.com/p/Dg9uC8XSD47/ | Cohesive accent-on-neutral contrast elevates simple layouts. | **Adopt (Principle) / Reject (Palette)** — Adopt contrast discipline; reject dark neon-violet. |
| **#47** | `@quanovaai` | https://www.instagram.com/p/DhDE3tvpMEI/ | Strict **60-30-10**: Desert Linen (`60%`) + Espresso Bark (`30%`) + Coral Flame (`10%`, `#FF543E`). | **Adopt** — Canonical Warm Editorial split. |
| **#56** | `@leohartman.ai` | https://www.instagram.com/p/Dg8UnRcoQVf/ | Mathematical tonal ramps using Fibonacci ratios. | **Adopt (Method)** — Use perceptual/mathematical steps for neutral & accent ladders. |
| **#62** | `@filipnphilip` | https://www.instagram.com/p/DgM8sGWJEwx/ | 90% calm warm neutrals so 10% primary CTA commands focus. | **Adopt** — Swap violet CTA for Terracotta/Coral. |
| **#63** | `@anside_design` | https://www.instagram.com/p/DgNNIryuVj1/ | Saturated 3D neon-purple ribbon gradient (`07 Grape Jelly`). | **Reject** — Clashes with Warm Editorial restraint. |
| **#67** | `@raghav_graphix` | https://www.instagram.com/p/DgHk69ATgwZ/ | Structured color-wheel harmonies (Analogous, Split-Complementary). | **Adopt** — Use Analogous/Split-Complementary warm harmonies. |
| **#76** | `@descomplicandosite` | https://www.instagram.com/p/DgFuX-OBLiQ/ | Derive surface/border/hover states as tonal shades of one brand hue. | **Adopt** — Matches DTCG semantic token ladders. |
| **#81** | `@raghav_graphix` | https://www.instagram.com/p/Df4Bp0GTR0p/ | Color psychology matched to domain trust & warmth. | **Adopt** — Linen, espresso, and olive over generic SaaS blue. |
| **#84** | `@designmotionhq` | https://www.instagram.com/p/Df9fWE8hcgI/ | **"Tint your grays"** (`4%–9%` undertone); never size a 3rd accent equally. | **Adopt (Strongly)** — Critical rule for surfaces & hairline borders. |
| **#90** | `@raghav_graphix` | https://www.instagram.com/p/Df69ofgzlkD/ | 5 fundamentals: Hue, Saturation, Value contrast, Temperature, Proportion. | **Adopt** — Enforces warm temperature + APCA contrast. |
| **#95** | `@illustrator.blog_artist` | https://www.instagram.com/p/DfogTvlnyPw/ | Nature-sampled 6-step olive/avocado tonal ramp (`#0E2010` → `#E5EDDE`). | **Adopt** — Pairs naturally with cream + terracotta. |
| **#100** | `@webconbelen` | https://www.instagram.com/p/Dffjxi1sJBU/ | **Warm Cream + Olive Green + Terracotta** triad. | **Adopt (Core Benchmark)** — Quintessential Warm Editorial triad. |

---

## Part 2 — Surface Physics & Material Discipline

| # | Handle | URL | Core Visual Rule | Verdict (Warm Editorial) |
| :--- | :--- | :--- | :--- | :--- |
| **#9** | `@code.xr` | https://www.instagram.com/p/DhVbOVNyo1r/ | Floating frosted-glass pill tabs with 1px specular rim. | **Conditional / Reject as Default** — Transient media overlays only; opaque warm-paper for core chrome. |
| **#10** | `@shimul_billah05` | https://www.instagram.com/p/Dg-O4WNy3HY/ | Dark translucent vertical glass sidebar over blurred imagery. | **Reject** — Reduces POS scanability. |
| **#11** | `@ali.builds.things` | https://www.instagram.com/p/DhM5wJeTBda/ | CSS Blur vs Liquid Glass (edge refraction & lens distortion). | **Reject (Core Surfaces)** — Noisy for reading/POS/ledger screens. |
| **#22** | `@uimunna` | https://www.instagram.com/p/DhSgG0INYA_/ | Tactile soft-matte Day/Night capsule toggle on warm cream. | **Adopt (Refined Accent)** — Isolated interactive toggles only. |
| **#26** | `@mohammad_ali_121211` | https://www.instagram.com/p/DhR8KJexFsy/ | Soft-matte OTP keypad with horizontal error shake feedback. | **Adopt (with Contrast Guard)** — Great for PIN/POS numpads with WCAG contrast. |
| **#34** | `@muntasirliton` | https://www.instagram.com/p/DhKu4AGOX2c/ | Soft layered login card with pill tabs & polarity transition. | **Conditional Adopt** — Keep spacing/radii; use crisp 1dp warm strokes instead of soft-shadow wells. |
| **#45** | `@uxmurad` | https://www.instagram.com/p/Dg_zn6wgHAV/ | Matte off-white bento cards + warm coral-orange (`#FF5A1F`) active states. | **Adopt** — Strong Warm Editorial fit. |
| **#55** | `@code.xr` | https://www.instagram.com/p/DhHyNnoTlEC/ | Translucent frosted-glass icon rail over photography. | **Reject** — Sacrifices label clarity; use grounded opaque warm rail. |
| **#58** | `@sk_radwoan03` | https://www.instagram.com/p/Dg7CeRMRFZ7/ | Brushed-chrome Liquid Metal specular reflections. | **Reject** — Conflicts with Warm Editorial paper-and-ink restraint. |
| **#59** | `@clevr_ai` | https://www.instagram.com/p/DgjWMe4BnN6/ | Dark frosted-glass sidebar with neon lime-green active pill. | **Reject** — High-fatigue neon-on-dark-glass. |
| **#92** | `@ali.builds.things` | https://www.instagram.com/p/Df9wMrTTC6K/ | Optical Glass UI with Snell 3D refraction & RGB prism aberration. | **Reject (Core UI)** — Chromatic fringes degrade typography legibility. |

---

## Part 3 — Component Anatomy & Layout Grids

| # | Handle | URL | Core Visual Rule | Verdict (Warm Editorial) |
| :--- | :--- | :--- | :--- | :--- |
| **#2, #29** | `@ignat.designer` | https://www.instagram.com/p/DhSSk3TCoYU/ | 49–50 named atomic parts (`NavItem`, `RailItem`, `ApprovalCard`, `StatBlock`). | **Adopt** — Matches UniDesign slot architecture. |
| **#13** | `@davidm_ai` | https://www.instagram.com/p/Dg2fuYFg6xd/ | Responsive Bento Grid (`repeat(4, 1fr)`, `16px` gutter) across 4 breakpoints. | **Adopt** — Use on warm-tinted neutral canvas. |
| **#18** | `@webdesign_786` | https://www.instagram.com/p/DhUtLSpg72N/ | Editorial Magazine Grid (`Lume`): warm cream/sand + bold display type. | **Adopt (Core Benchmark)** — Quintessential Warm Editorial layout. |
| **#27** | `@praystation` | https://www.instagram.com/p/Dg9j-pUFs1w/ | Pure vector processing (`HYPE V2.1.0`), zero raster bloat. | **Reject (Aesthetic) / Adopt (Discipline)** — Keep pure vector precision. |
| **#38** | `@mc2.0001` | https://www.instagram.com/p/DhHcKn-AWu6/ | 12-column SaaS analytics grid: KPI strip + 2-col charts + hairline table. | **Adopt** — Swap cold slate for warm-tinted neutrals. |
| **#57** | `@imdpksaini` | https://www.instagram.com/p/Dg442dLKquV/ | 16 button styles taxonomy mapped to action hierarchy. | **Adopt (Subset)** — `Solid`, `Outline`, `Pill`, `Icon`, `Text Link`, `Toggle`. |
| **#64, #86** | `@ignat.designer` | https://www.instagram.com/p/DgN4mqisMGQ/ | 30+ screen kit & SaaS shell with 1px hairline borders instead of heavy shadows. | **Adopt** — Gold-standard multi-screen systemization. |
| **#72** | `@davidm_ai` | https://www.instagram.com/p/DgI8bu8A9SQ/ | Responsive Magazine Layout (`Base` → `768px` → `1024px` lead + stack). | **Adopt (Strongly)** — Asymmetric editorial hierarchy. |

---

## Part 4 — UX Research, Signal Triage & Ecosystem Mapping

### Cluster A: AI Signal Triage & Agentic Workspaces
- **Patterns**: `#4` *Quizvio* (spring-snap customizable widgets), `#7` *Dichro* (`1,284 signals in → 3 out`), `#16/#21/#25/#28/#37` `@nuvio.on` (deadline & revenue-at-risk exception queues), `#20` *Resolva* (AI support workspace), `#53` `@2f.glass` (natural-language chart querying), `#88` & `#96` *Wayline* (autonomous agent feed + route exception triage), `#99` *MiseFlow* (`9 notifications. 4 need you`).
- **Ecosystem Mapping**:
  - **UniRetail**: *"4 items need you"* daily store triage (low stock, unpaid khata dues, pending GST sync, distributor due countdowns).
  - **UniMed**: Drug license & batch-expiry triage (`14 batches expiring <30d`) + prescription verification queue.
  - **UniCortex**: Separate autonomous Prime completions from human-approval gates + natural-language query bar.
  - **UniInstaVault**: Auto-cluster saved posts, surfacing only uncategorized/high-value patterns for review.

### Cluster B: AI Thinking States & Loading UX
- **Patterns**: `#52` `@builtbyzeroth` (*25 Ways to Show AI Thinking*: Pulse Core, Token Stream, Shimmer Bar, Matrix Scan, Lattice Build, Cipher Lock, Step Ladder, etc.), `#75` `@uday.posia` (`380ms` skeleton vs `710ms` spinner perceived latency), `#85` `@yogesh_creatives` (Skeletons for predictable layouts; Spinners only for indeterminate actions).
- **Ecosystem Mapping**:
  - **UniRetail / UniMed**: Skeleton-first loading for SKU/patient/invoice search; `Step Ladder` / `Shimmer Bar` for GST e-Invoice & GS1 verification.
  - **UniCortex**: Collapse 25 decorative animations into 4 deterministic Intent Thread phases (`Parsing`, `CheckingEvidence`, `DraftingPlan`, `AwaitingApproval`).

### Cluster C: Navigation, Sidebars, Tabs & Search
- **Patterns**: `#9` Glassy Tabs, `#10/#55` Floating Icon Rail, `#59` Collapsible Workspace Sidebar, `#44` 6 Search Bar motions (`Focus ring`, `Expand`, `Lift`, `Float label`, `Glow`, `Cancel slide`), `#49` 9 Mobile UI Patterns, `#66` 7 UX Navigation Architectures, `#73` 6 Tab Bar Transitions (`Sliding Pill`, `Liquid Blob`, `Floating Notch`, `Icon Fill`, `Expanded Label`, `Bubble Float`), `#97` 6 Menu Reveals.
- **Ecosystem Mapping**:
  - **UniRetail**: Thumb-zone `Tab Bar` + `Bottom Sheet` + `Speed Dial` for mobile POS; `Focus ring` + `Cancel slide` for SKU/IMEI search.
  - **UniCortex / UniDesign**: Grounded opaque warm `SideNavigationPanel` with `Sliding Pill` spring indicator (`StiffnessMediumLow`, `DampingRatioNoBouncy`).

### Cluster D: Micro-Interactions, Controls & Accessibility
- **Patterns**: `#60` `@ale.uiux` (`>= 48px` min height + `>= 4.5:1` WCAG AA contrast), `#26` OTP shake feedback, `#32` Resilient upload progress + inline `Retry`, `#50` 12 Inbox gestures, `#51` Custom pull-to-refresh, `#54` 10 Commerce micro-details (`Button squeeze`, `Instant form tick`, `Count-up numbers`, `Hold & confirm` `#70`), `#61` 6 Switch variants, `#68` 8 Scroll animations, `#79` 42-item *ABC of UI*.
- **Ecosystem Mapping**:
  - **UniRetail / UniMed**: `>= 48dp` targets on all billing/numpad controls; `Hold & confirm` for irreversible actions (voiding invoice / controlled-substance dispense).

### Cluster E: User Flows, Prompting Dictionaries & Domain Portals
- **Patterns**: `#30` Anatomy of UI/UX, `#82` UI vs UX separation, `#41` E-commerce Flow, `#46` Login/Auth FSM, `#69/#78` Fintech KYC & Wallet Flow, `#77` 100 UI Component Names Dictionary, `#74` Size & Aspect Ratio Cheat Sheet, `#33` 18 Security Locks Checklist, `#93` Apple 2026 Design Playbook, `#17/#24` Logistics/Yard portals, `#19` Healthcare 24/7 vitals dashboard, `#94` GST Billing Software.

---

## Part 5 — Engineering Translation Table (UniDesign Compose & Web)

| Pattern | UniDesign Status | Jetpack Compose Rule | Web CSS / React Equivalent |
| :--- | :--- | :--- | :--- |
| **Tinted Warm Neutrals** | **ALREADY IN UNIDESIGN** (`#FFF8F4`, `#EEE7DF`, `#202725`) | Read strictly from `UniTheme.colors` / `unidesign.tokens.json`. Zero hardcoded hexes. | CSS custom properties (`--uni-surface`, `--uni-surface-subtle`, `--uni-on-surface`). |
| **60-30-10 Guardrail** | **PARTIAL → FORMALIZE** | 60% `surface`, 30% `surfaceSubtle`, 10% `primary` + semantic tokens. No default violet. | Semantic utility classes (`bg-canvas`, `bg-subtle`, `text-accent`). |
| **Signal Triage Card** | **PARTIAL → EXTENDS `UniAttentionItem`** | `UniPanel(Interactive)` / `UniAttentionItem`. Flexible title **MUST** use `Modifier.weight(1f, fill = false)` + `maxLines = 1, Ellipsis` so `UniStatusBadge` never starves. | Flex row with `min-width: 0; flex: 1 1 auto` + `flex-shrink: 0` on `<UniStatusBadge />`. |
| **25 AI Thinking States** | **NEW (COLLAPSE TO 4 STATES)** | Map to 4 Intent Thread phases via `AnimatedContent` + `LocalReducedMotion` fallback; L0 works offline with 0 AI states. | React FSM (`Ask \| Plan \| Run \| Offline`) + `prefers-reduced-motion: reduce`. |
| **Skeleton-First Loading** | **NEW PRIMITIVE (`UniSkeleton`)** | Warm neutral `surfaceSubtle` → `surfaceVariant` pulse/shimmer (`rememberInfiniteTransition`), disabled on reduced motion. | `<UniSkeleton />` with warm-sand CSS sweep + `aria-busy="true"`. |
| **Sliding Pill + Rail** | **NEW (PILL = YES; BLUR = RESTRICTED)** | `animateDpAsState(spring(StiffnessMediumLow, DampingRatioNoBouncy))`. Avoid blanket `Modifier.blur()`. | Framer Motion `layoutId="nav-pill"` (`stiffness: 350, damping: 32`). No blanket `backdrop-filter`. |
| **48dp Touch & Contrast** | **ALREADY IN UNIDESIGN → EXTEND CI** | `Modifier.defaultMinSize(48.dp, 48.dp)`; filled `UniStatusBadge` (`>= 5.16:1` light / `>= 7.37:1` dark). | `min-width: 48px; min-height: 48px`; automated WCAG `>= 4.5:1` token + rendered check. |

---

## Part 6 — Strict Reject List (Do NOT Adopt from Instagram)

1. **Blanket Glassmorphism / Heavy `backdrop-filter` Blur** — degrades POS legibility in bright showroom lighting and causes GPU frame drops on mid-tier tablets.
2. **Translucent Alpha Status Pills (`alpha = 0.14f`) on Warm Surfaces** — fails WCAG 4.5:1 (`4.31:1` success, `4.42:1` warning on `#EEE7DF`). Filled `status` + `onStatus` pills are mandatory.
3. **25 Decorative / Pulsing AI Animations** — violates *"no pulsing animations"* and L0 offline baseline.
4. **Violet/Neon AI Glows as Primary Accent** — violates Warm Editorial Visual Constitution (keep Terracotta + Evergreen).
5. **Color-Only Dots, Auto-Dismiss Timers, or Swipe-to-Delete Mutations** — violates `UniAttentionItem` safety invariants.
6. **Card-Everything / Nested-Panel Grids for Tabular Data** — use `UniDataRow` for operational lists.
7. **Unbounded Horizontal Rows Without `weight(1f, fill = false)`** — causes badge/value starvation on narrow viewports and 200% font scale.

---

## Part 7 — Pattern: 2-Stage Progressive Inventory Drill-Down (`Stage A: Donut + Brand Cards -> Stage B: Smart Series Tabs + Zero-IMEI Model+Qty -> Stage C: On-Tap IMEI Sheet`)

Adopted from **Inventory 2.0 (v4.1) MyDukaan-Inspired Showroom Pattern** for high-density retail/mobile showroom catalogs:

1. **Uncluttered Top Bar & Extended FAB Clearance**:
   - Top App Bar MUST cap trailing actions at `<= 2` primary icon buttons + `⋮` overflow menu.
   - Primary action uses an Extended `+ Stock In` FAB; the underlying `LazyColumn` MUST apply `contentPadding = PaddingValues(bottom = 112.dp)` (`>= 112.dp`) so the final card never clips beneath the FAB.
2. **Brand Share Donut Chart (`Stage A`)**:
   - `Canvas` Donut visualization (`UniDonutHealthCard` / Compose `Canvas`) paired with a **Top 3 Brands + Others** legend and a compact `Aging >30d` status pill.
   - Below the donut, tappable Brand Cards present aggregate stock counts and drill into `Stage B` on tap.
3. **Zero-IMEI Front Rule (`Stage B` -> `Stage C`)**:
   - `Stage B` model rows display **Model + Qty + Variant/Color counts only**. Raw 15-digit IMEI lists are never rendered on the front list.
   - Serial/IMEI details are disclosed lazily in `Stage C: On-Tap IMEI Sheet` (bottom sheet on model tap) or automatically when an explicit `>= 6` digit IMEI scan/search query is entered.
4. **Smart Series-Tab Threshold**:
   - Series filter tabs in `Stage B` appear **only when `distinctNonBlankSeries.size >= 2`**. Brands with `0` or `1` series hide the tab bar to avoid redundant chrome.
5. **RBAC Financial Wall**:
   - `VIEW_PURCHASE_NLC` permission strictly gates Dealer Price (DP) and Purchase Cost visibility across Stage A, Stage B, and Stage C. Without `VIEW_PURCHASE_NLC`, surfaces render Qty and MOP/Selling Price only.
6. **Theme Parity, Touch Bounds & Anti-Starvation**:
   - All surfaces, strokes, and chart segments resolve from `MaterialTheme.colorScheme` / `UniTheme.colors` with full Light/Dark parity.
   - Every interactive target enforces `>= 48.dp` minimum touch bounds (`Modifier.defaultMinSize(48.dp, 48.dp)`).
   - Every horizontal `Row` pairing dynamic brand/model text with Qty or `Aging >30d` badges MUST apply `Modifier.weight(1f, fill = false)` with `maxLines = 1, overflow = TextOverflow.Ellipsis` on the flexible text.
