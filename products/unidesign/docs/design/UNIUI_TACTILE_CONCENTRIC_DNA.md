# UniUI 2.0 & UniDesign Canonical DNA — Tactile Concentric Tonalism

**Status:** Absorbed into `UniForge 3.0` (`sdk/uniui/uniui-tokens`) and `UniDesign`
**Synthesis Ratio:** 85% Google Material 3 Expressive Structural Core + 15% Apple HIG Optical & Concentric Craft

---

## 1. Surface Physics (`UniSurfaceTier` L0–L3)
- **L0 Canvas (`#F5F3EE` Warm Porcelain / `#0E1116` Obsidian S0)**: 100% opaque, glare-safe for 8–10h showroom shifts.
- **L1/L2 Cards & Heroes (`#FFFFFF` Ivory / `#EDE9E0` Subtle)**: 100% opaque with `1.dp` hairline border (`#D7C4B9` / `#EFE3DC`). Zero translucent glass over dense SKU lists, carts, or ledgers.
- **L3 Floating Chrome (Bottom Nav Dock, `UniCortex` Command Pill, Modals)**: Only tier permitted to use `CONTROLLED_GLASS_BLUR`, gated by `budgetNoBlur` with automatic solid `scrimFallback` on mid-range Android GPUs.

## 2. Concentric Corner Math & Touch Ergonomics
- Enforce `UniDimensions.concentricRadiusDp(outerDp, paddingDp)` (`R_inner = max(6, R_outer - padding)`): e.g. `20.dp` card with `10.dp` padding yields `10.dp` inner badge/CTA radius.
- Minimum `48.dp` touch target (`minTouchTargetDp = 48`), `52–56.dp` for primary billing CTAs, with high-frequency actions anchored in the bottom 45% Easy Thumb Zone.

## 3. Dual Mechanical Motion Physics (`UniMotion`)
- **High-Frequency POS / Input Springs (`PillStiffness = 380f`, `PillDampingRatio = 0.92f`)**: Zero jelly overshoot during rapid barcode scanning, quantity taps, and numpad entry.
- **Macro Spatial Springs (`SpatialStiffness = 320f`, `SpatialDampingRatio = 0.80f`)**: Reserved strictly for bottom-sheet expansion, modal transitions, and payment confirmation.

## 4. Tabular Financial Typography & Color Governance
- Enforce `fontFeatureSettings = "tnum, lnum"` across `headlineSmall`, `titleLarge/Medium/Small`, `body*`, and `label*` so `₹` totals and GST rows never jitter.
- Lock semantic colors (Emerald profit, Terracotta/Crimson due/alert, Okabe-Ito 8-color chart palette) — never allow wallpaper dynamic theming to override financial meaning.

## 5. Proportional Layout, Gestalt Fibonacci Spacing & Focal Geometry
- **Asymmetric Layout Division (`61.8% / 38.2%`)**: Split hero/primary vs support regions at `0.618f` / `0.382f` (`UniLayoutRatios.GOLDEN_MAJOR` / `GOLDEN_MINOR`) instead of naive 50/50 equality. Card media vs content uses `1.618:1` (`GOLDEN_ASPECT`).
- **Focal Point Intersection (`0.618` / `0.382`)**: Anchor primary hero headings, product photography, and primary CTAs on the `61.8%` intersection lines rather than dead-center.
- **Gestalt Proximity Spacing Invariant (`SpaceXs < SpaceSm < SpaceMd < SpaceLg < SpaceXl`)**:
  - **App UI (4dp-snapped Fibonacci `UniSpacing`)**: `8.dp` (icon->label) -> `12.dp` (title->subtitle) -> `20.dp` (card inner padding) -> `32.dp` (section gap) -> `52.dp` (page/hero margin).
  - **Poster / Web CSS (`UniPosterSpacing`)**: `--space-xs: 8px; --space-sm: 13px; --space-md: 21px; --space-lg: 34px; --space-xl: 55px;`.
- **Dual Modular Type Scale (`UniTypeScale`)**:
  - **App UI (`1.25` Major Third)**: `12 / 16 / 20 / 25 / 31` (snapped to 4dp/2dp grid, floor `>= 11.sp`), heading line-height `1.2x`, body `1.5x`.
  - **Poster / Hero Banner (`1.618` Golden Ratio)**: `110 / 68 / 42 / 26 px` (`Next = Current / 1.618`).


## 6. Anti-AI-Slop Polish Invariants
- **Consistent Left Reading Edge**: Left-align all reading/list/form content; center-align strictly for Hero, Empty, and Success states.
- **Hierarchy Through Space (No Nested Card Slop)**: Avoid card-inside-card-inside-card nesting; separate sub-sections with `UniSpacing` (`8/12/20/32/52 dp`) and typography weight before adding borders.
- **Single Icon Family & Zero Raw Emojis**: Use Material vector icons (`24.dp` standard / `18.dp` compact) consistently; never embed raw Unicode emojis in production UI controls.
- **Consistent Media Geometry**: Uniform `4:3` (or `1:1` avatar) aspect ratios with concentric corner radii.
- **3-State Interaction Feedback**: Every tappable control has a pressed state; every submit/payment action renders explicit **Loading** and **Success** feedback.
