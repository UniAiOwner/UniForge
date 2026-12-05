# UniForge UI/UX Anatomy Bible (Overnight Autonomous Study)

**Study Window:** 2026-12-05 00:45 AM – 10:00 AM IST  
**Curriculum:** 111 Curated Sources (`PLANNING/UI_DESIGN_100_SOURCES.md`)  
**Storage:** `.unigov/design_knowledge.json` + `UniMemory` (`semantic_triplets`)

---

## Core UI Anatomy Framework (10 Layers)
1. **Token Architecture (W3C DTCG):** Primitive -> Semantic -> Component tokens (`color`, `dimension`, `typography`, `motion`).
2. **Color & Contrast Physics:** WCAG 2.2 `>= 4.5:1` body text, `>= 3.0:1` UI controls, OKLCH perceptual uniformity, dark-surface elevation without pure `#000000` crush.
3. **Typography & Optical Scale:** Display / Headline / Title / Body / Label hierarchy, `1.4x–1.5x` line-height, `tabular-nums` (`tnum`) for all prices, quantities, and ledger balances.
4. **Spatial Grid & Rhythm:** 4dp/8dp base grid, 16dp outer screen margins, 12dp–16dp card gaps, `Modifier.weight(1f)` anti-starvation in horizontal rows.
5. **Touch & Target Ergonomics:** Minimum `48x48dp` (Android) / `44x44pt` (iOS) interactive hitboxes, thumb-zone primary CTAs at bottom-reach.
6. **Surface & Depth Language:** Squircle G2 continuous corners (`12dp–24dp`), subtle 1dp hairline borders, translucent glass reserved for navigation/overlays.
7. **Component Anatomy:** Explicit `Loading` (skeleton), `Empty` (actionable CTA), `Error` (retry + reason), `Offline` (sync badge), and `Success` states.
8. **Navigation & Adaptive Breakpoints:** Compact phone (`<600dp` bottom bar / modal sheets) -> Medium/Expanded tablet (`>=600dp` rail + Navigation 3 master-detail).
9. **Motion & Spring Physics:** Harmonic springs (`stiffness`, `dampingRatio`) over rigid linear easing, respecting `prefers-reduced-motion`.
10. **Accessibility & Domain Safety:** Screen-reader `contentDescription`, keyboard/focus traversal, zero-glare shop-floor contrast, and integer-paise numeric clarity.

---

## Hourly Study Logs
*(Updated automatically each hour overnight until 10:00 AM IST)*

### Batch 1 (00:42 AM IST) — Design Systems & Token Standards (Sources 1–12)
- **Status:** `12/12` fetched & verified (`0` failures), stored in `.unigov/design_knowledge.json` & synced to `UniMemory`.
- **Key Anatomy Takeaways:**
  - Every top-tier system (Material 3, Apple HIG, Fluent 2, Carbon, Polaris, Primer, Radix, shadcn/ui) separates **Primitive Tokens -> Semantic Tokens -> Component Tokens**.
  - Interactive controls require strict **contrast (`>= 4.5:1` text, `>= 3.0:1` UI)** and **minimum hitbox sizing (`48dp` / `44pt`)** independent of icon visual size.
  - Component APIs must expose explicit state variants (`default`, `hover/pressed`, `disabled`, `loading`, `error`) cleanly.

### Batch 2 (01:30 AM IST) — Token Specs & Jetpack Compose UI Anatomy (Sources 13–24)
- **Status:** `12/12` fetched & verified (`0` failures, `24/111` total stored in `.unigov/design_knowledge.json` & `UniMemory`).
- **Sources Studied:** W3C DTCG, Style Dictionary, Open Props, Compose Material 3, Compose Layouts Basics, Adaptive Layouts, Animation & Springs, Edge-to-Edge Insets, Android Accessibility, Text & Typography, Navigation, Haze Frosted Glass.
- **Key Anatomy Takeaways:**
  - **DTCG & Style Dictionary:** Multi-platform token compilation requires `$type` + `$value` separation so Android `Color.kt`, CSS custom properties, and iOS assets stay 100% synced.
  - **Compose Layout & Insets:** Edge-to-edge (`enableEdgeToEdge`) requires explicit `WindowInsets` / `Scaffold(contentWindowInsets)` padding so content never collides with status/navigation bars; `Row` flexible labels need `Modifier.weight(1f)` to prevent truncation.
  - **Adaptive & Motion:** `WindowSizeClass` drives Compact -> Medium/Expanded layout switching, while spring physics (`spring(dampingRatio, stiffness)`) replace rigid duration curves.

### Batch 3 (02:30 AM IST) — Android Modular UI & Modern CSS Layout Physics (Sources 25–36)
- **Status:** `12/12` fetched & verified (`0` failures, `36/111` total stored in `.unigov/design_knowledge.json` & `UniMemory`).
- **Sources Studied:** Now in Android, Wear OS Compose M3, Android Glance Widgets, Tailwind CSS Theme & Responsive Design, MDN CSS Grid, Flexbox, Container Queries, Subgrid, CSS-Tricks Grid/Flexbox, Every Layout.
- **Key Anatomy Takeaways:**
  - **Container-Driven Responsiveness:** Modern web/desktop UI relies on **Container Queries (`@container`) + CSS Subgrid** so cards adapt to their parent pane width rather than only viewport media queries.
  - **Intrinsic Sizing & Anti-Overflow:** Using `minmax(0, 1fr)` in CSS Grid (and `Modifier.weight(1f)` in Compose `Row`) prevents long product/customer names from breaking layout alignment.
  - **Tailwind `@theme` Tokens:** Binding semantic CSS variables (`--color-primary`, `--radius-card`) in `@theme` keeps web and mobile DTCG tokens aligned.

### Batch 4 (03:30 AM IST) — Modern CSS Components & Typography Anatomy (Sources 37–48)
- **Status:** `12/12` fetched & verified (`0` failures, `48/111` total stored in `.unigov/design_knowledge.json` & `UniMemory`).
- **Sources Studied:** Modern CSS Solutions, Open UI, Base UI, Butterick's Practical Typography, Google Fonts Knowledge, Type Scale, Modular Scale, Variable Fonts Guide, Inter, Plus Jakarta Sans, JetBrains Mono, Tabular Numerals (`font-variant-numeric`).
- **Key Anatomy Takeaways:**
  - **Tabular Numerals (`tnum`):** Every price, quantity, tax, and ledger balance MUST use `tabular-nums` (`fontFeatureSettings = "tnum"` in Compose, `font-variant-numeric: tabular-nums` in CSS) so columns align vertically with zero jitter during live edits.
  - **Modular Type Scale & Line Length:** Body text stays readable at `45–75` characters per line with `1.4x–1.5x` line-height, while display KPI numbers use tight tracking (`-0.02em`) and higher weight (`600–700`).
  - **Unstyled Accessible Primitives:** Separating behavior/keyboard focus (Open UI / Base UI) from visual skinning keeps interactive controls accessible across themes.

### Batch 5 (04:30 AM IST) — Color Physics, OKLCH, APCA & Visual Laws (Sources 49–60)
- **Status:** `11/12` fetched & verified (`1` timeout/404: `Web.dev Color & Contrast`, `59/111` total stored in `.unigov/design_knowledge.json` & `UniMemory`).
- **Sources Studied:** Web Typography, WCAG 2.2 Contrast Minimum, APCA Readability Criterion, OKLCH in CSS, Radix Colors, Tailwind Color Palette, Material Color Utilities, Adobe Leonardo, ColorBox by Lyft, Material Dark Theme Elevation, Laws of UX.
- **Key Anatomy Takeaways:**
  - **OKLCH Perceptual Uniformity:** Unlike HSL where 50% lightness looks wildly different in yellow vs blue, OKLCH keeps perceived brightness constant across hues — ideal for generating balanced semantic palettes.
  - **WCAG 2.2 + APCA:** Standard `>= 4.5:1` luminance ratio protects legibility, while APCA also accounts for font weight/polarity (light-on-dark needs slightly higher perceptual contrast for thin text).
  - **Dark Mode Surface Elevation:** Never use pure `#000000` everywhere with flat cards; elevate dark surfaces with progressive slate steps (`#0B1120 -> #111827 -> #1E293B`) + subtle 1dp rim borders.
  - **Laws of UX (Fitts's & Hick's Law):** Make primary CTAs large and within thumb reach (Fitts's Law), and limit simultaneous top-level choices to reduce decision time on busy shop floors (Hick's Law).

### Batch 6 (05:30 AM IST) — Spatial Ergonomics, Thumb Zones & Spring Craft (Sources 61–72)
- **Status:** `9/12` fetched & verified (`3` blocked/404: `8-Point Grid System`, `Responsive Breakpoints`, `Spacing & Rhythm`; `68` total stored in `.unigov/design_knowledge.json` & `UniMemory`).
- **Sources Studied:** NN/g Visual Hierarchy, NN/g F-Shaped Reading Pattern, Touch Target Sizing 48dp, Apple Touch Target 44pt, Thumb Zone Ergonomics, Card UI Design Patterns, Emil Kowalski Animations, Rauno Freiberg Craft, Motion Springs.
- **Key Anatomy Takeaways:**
  - **Thumb-Zone & 48dp/44pt Hitbox Physics:** Primary actions (Save, Pay, Scan, Checkout) belong in the lower natural thumb arc (`48dp+` hitbox with `>= 8dp` spacing between adjacent tappables to prevent mis-taps).
  - **Visual Hierarchy & F-Pattern Scanning:** Users scan top-left to right first; put KPI / Net Balance / Search at the top-left anchor, and group related card metadata cleanly instead of scattering badges.
  - **Craft & Spring Interruptibility:** High-craft animations (Emil Kowalski / Rauno Freiberg / Motion) use **interruptible springs** (`stiffness`, `damping`) so fast user taps never feel blocked by a slow animation.

### Batch 7 (06:30 AM IST) — Motion Physics, Haptics & Component Anatomy (Sources 73–84)
- **Status:** `11/12` fetched & verified (`1` 403/timeout: `Smashing Magazine Form UX`; `79` total stored in `.unigov/design_knowledge.json` & `UniMemory`).
- **Sources Studied:** View Transitions API, Reduced Motion, M3 Motion Physics, SwiftUI Springs, Shared Element Transitions, Haptic Feedback, Microinteractions, NN/g Data Tables, Bottom Sheets, Dialogs vs Sheets, Snackbar Timing.
- **Key Anatomy Takeaways:**
  - **Bottom Sheets vs Dialogs:** Use **Modal Bottom Sheets** on mobile for rich, thumb-reachable task flows (filters, batch pickers, payment methods); reserve **Dialogs** strictly for brief, critical confirmations (e.g., destructive delete).
  - **Data Table Readability:** Right-align numbers with `tabular-nums`, left-align text, keep row height `>= 48dp`, and provide sticky headers + horizontal scroll cues when columns exceed viewport width.
  - **Motion + Haptics + Reduced Motion:** Pair subtle haptic feedback with state-change confirmations (sale complete, scan success) and always honor `prefers-reduced-motion` / system animation scale.

### Batch 8 (07:30 AM IST) — States, Checkout, POS & Clinical/SaaS UX (Sources 85–96)
- **Status:** `11/12` fetched & verified (`1` 403/timeout: `Search & Filter Patterns`; `90` total stored in `.unigov/design_knowledge.json` & `UniMemory`).
- **Sources Studied:** Empty States, Skeleton Screens vs Spinners, Baymard Checkout UX, Error Messages, Command Palette, Progressive Disclosure, Square POS, Stripe Checkout, Linear Method, Vercel Design Guidelines, NHS Digital Service Manual.
- **Key Anatomy Takeaways:**
  - **Zero Dead-End States:** Empty states must always explain why a list is empty and offer a primary 48dp action CTA (`Add First Item`, `Scan Barcode`); loading states should use Skeleton placeholders matching final card geometry.
  - **Checkout & POS Speed (Square / Stripe / Baymard):** Keep payment method selection one tap away, show itemized GST/tax breakdown clearly, and highlight inline validation errors next to the exact field with constructive recovery guidance.
  - **Progressive Disclosure & Clinical Clarity (Linear / NHS):** Surface only the 20% most-used actions on the main canvas and tuck advanced settings into expandable sections or bottom sheets.

### Final Batch (Sources 97–111) — Government Accessibility, Offline-First, & Academic HCI Research
- **Status:** `14/15` fetched & verified (`1` 404/timeout: `Tablet Master-Detail Ergonomics`), bringing total verified stored patterns to **`104 / 111`**.
- **Sources Studied:** GOV.UK Design System, USWDS, Offline-First UI Patterns, High-Contrast Shop-Floor Legibility, A11Y Project Checklist, Inclusive Components, Web.dev Learn Design & Accessibility, Deque University, Stark Accessibility Library, Google Design, arXiv `cs.HC`, OpenAlex UI/UX Literature, Chrome DevTools Accessibility Audit.
- **Key Anatomy Takeaways:**
  - **Offline-First & Shop-Floor Resilience:** Always show explicit offline/sync state indicators (`Pending Sync`, `Saved Offline`), never block billing on network latency, and maintain high-glare contrast (`>= 4.5:1`).
  - **Universal Accessibility (GOV.UK / USWDS / Deque / A11Y Project):** Clear labels above inputs (not placeholder-only), keyboard focus rings, logical heading order, and descriptive error summaries.
  - **Research-Backed UI:** Pair empirical HCI usability findings (arXiv/OpenAlex) with deterministic build-time checks (`UniForge DesignEngine` + `Screen Studio v4` + `uiautomator`).

---

## Final Overnight Mastery Summary
- **Total Curated Sources:** `111` ([UI_DESIGN_100_SOURCES.md](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniForge/PLANNING/UI_DESIGN_100_SOURCES.md))
- **Successfully Fetched & Verified:** `104` (`7` external URLs returned 403/404/timeout)
- **Stored in:** `.unigov/design_knowledge.json` + `UniMemory` (`semantic_triplets`) + `PLANNING/UI_ANATOMY_BIBLE.md`
