# 10 — Motion Physics, 16 Smart Loaders & 3-Tier AGSL Shaders

> **Source**: `InstaVault 248` (`@uiximran`, `@uiux_maryambintkarim`, `@uxdeepdesign`, `@alexander.tiler`, `@ali.builds.things`, `@yogesh_creatives`) + `UniUI 2.0` (`OriginOS 7` & `GATE-GLASS-BUDGET`).

---

## 1. 16 Context-Matched Smart Loaders

Never ship a generic spinner when progress, morphing transition, or target layout is known.

| Class | Loaders | Best Usage |
| :--- | :--- | :--- |
| **Determinate (2)** | `Liquid Fill`, `Odometer` | Known byte/upload progress (`[068]`, `[217]`), live rupee/KPI roll (`[107]`, `[114]`) |
| **Transitional (2)** | `Check Morph`, `Button Morph` | Inside 48dp action buttons (`S1 -> S2`) to lock double-taps (`[125]`) |
| **Indeterminate (12)** | `Comet Ring`, `Elastic Dots`, `Skeleton Sweep`, `Halftone Blob`, `Tilted Orbit`, `Pulse Bars`, `Hourglass Flip`, `Infinity Trace`, `Card Shuffle`, `Grid Ripple`, `Thinking Text`, `Newton's Cradle` | `Thinking Text` / `Halftone Blob` for AI streaming; `Skeleton Sweep` **only** when destination route is certain (`[164]`) |

### 4-Signal Button FSM (`[125]`)
- **S0 (Press)**: `< 16ms` tactile ripple/scale.
- **S1 (Loading)**: `> 100ms` morphs inside button bounds, locks re-entry.
- **S2 (Done)**: `Check Morph`, `"Copied!"`, fly-to-cart.
- **S3 (Careful)**: `150ms` horizontal shake, `Hold to confirm` for destructive actions (`[093]`), `4s` Undo toast.

---

## 2. Material 3 Expressive Springs (`Spatial` vs `Effects`)

```text
F = -k * x - c * v,   zeta = c / (2 * sqrt(m * k))
```

- **Spatial Springs** (position, bounds, card morph): `stiffness = 420f`, `dampingRatio = 0.82f`, **always gesture-interruptible**.
- **Effects Springs** (opacity, color, tint, elevation): `stiffness = 900f`, `dampingRatio = 1.0f` (**critically damped**, zero overshoot).
- **Reduced-Motion Fallback**: When OS Animator Duration Scale = `0` or Reduced Motion is enabled, collapse spatial travel to `0–90ms` cross-fade/snap.

---

## 3. 120Hz TBDR GPU Budget (`8.33ms`) & 3-Tier Android Liquid Glass

At 120Hz, TBDR mobile GPUs have **`8.33ms`** total frame time. Flat CSS blur turns to grey mush (`[044]`, `[238]`), while unconstrained blur blows the GPU budget.

| Android Tier | Rendering Engine | Viewport Cap | Fallback / Scrim Guard |
| :--- | :--- | :--- | :--- |
| **API 33+** | Single-pass `AGSL RuntimeShader` (SDF Snell refraction + Fresnel) | **Max 2** glass surfaces | Scrim alpha `>= 0.72` (light) / `>= 0.78` (dark) under text |
| **API 31–32** | `RenderEffect.createBlurEffect(24dp)` + `ColorMatrix` (`1.15–1.25x` sat) | **Max 1** glass surface | `1dp` Fresnel hairline border |
| **API <= 30** | **Zero live blur** — opaque tonal matte (`92–96%` alpha) | **0** live blur | `1dp` hairline (`>= 3.0:1` WCAG SC 1.4.11) |

- **Scrolling Card Ban**: Live blur is strictly for floating chrome (`floating_dock`, `dialog`, `modal_sheet`), **never** scrolling cards.
- **Zero-Allocation Draw**: Hoist `Paint`, `Path`, `Brush`, and `RuntimeShader` via `remember {}` outside `Canvas`.

---

## 4. Verified Reference Images

- [020_uiximran_DhcFn48gVcJ.jpg](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniInstaVault/downloads/UI_Designing_Recent/020_uiximran_DhcFn48gVcJ.jpg) — 16 Smart Loaders
- [024_uiux_maryambintkarim_Dhcv0uHIK-5.jpg](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniInstaVault/downloads/UI_Designing_Recent/024_uiux_maryambintkarim_Dhcv0uHIK-5.jpg) — 4-Signal Button FSM
- [108_uxdeepdesign_Dg4InTFzcoQ.jpg](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniInstaVault/downloads/UI_Designing_Recent/108_uxdeepdesign_Dg4InTFzcoQ.jpg) — Liquid Glass Physics
- [105_alexander.tiler_DgONpXoN_mR.jpg](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniInstaVault/downloads/UI_Designing_Recent/105_alexander.tiler_DgONpXoN_mR.jpg) — Liquid Glass vs CSS Blur
- [011_ali.builds.things_DhM5wJeTBda.jpg](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniInstaVault/downloads/UI_Designing/011_ali.builds.things_DhM5wJeTBda.jpg) — 11 Refractive Glass Widgets
- [085_yogesh_creatives_Df-HD54z0eW.jpg](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniInstaVault/downloads/UI_Designing/085_yogesh_creatives_Df-HD54z0eW.jpg) — Skeleton vs Spinner Rule
- [instavault_148_sheet_6.jpg](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniForge%203.0/packages/ui_designer/src/ui_designer/design_intelligence/reference_assets/instavault_148_sheet_6.jpg) — Contact Sheet 6

## Per-Image Knowledge Folders (`items/`)
- [011_follow_and_comment_wipe_to_get_all_11_intera](items/011_follow_and_comment_wipe_to_get_all_11_intera/knowledge.md)
- [020_16_ways_to_make_waiting_feel_good](items/020_16_ways_to_make_waiting_feel_good/knowledge.md)
- [024_every_tap_deserves_an_answer](items/024_every_tap_deserves_an_answer/knowledge.md)
- [042_your_numbers_don_t_have_to_be_boring](items/042_your_numbers_don_t_have_to_be_boring/knowledge.md)
- [056_nobody_notices_them_everybody_feels_them](items/056_nobody_notices_them_everybody_feels_them/knowledge.md)
- [085_skeleton_or_spinner_which_one_is_right](items/085_skeleton_or_spinner_which_one_is_right/knowledge.md)
- [086_liquid_glass_but_make_it_a_dashboard](items/086_liquid_glass_but_make_it_a_dashboard/knowledge.md)
- [092_follow_and_comment_glass_to_get_the_link_onl](items/092_follow_and_comment_glass_to_get_the_link_onl/knowledge.md)
- [105_same_card_on_five_backdrops_the_css_blur_tur](items/105_same_card_on_five_backdrops_the_css_blur_tur/knowledge.md)
- [108_liquid_glass_and_frosted_glass_look_the_same](items/108_liquid_glass_and_frosted_glass_look_the_same/knowledge.md)
- [instavault_148_sheet_6](items/instavault_148_sheet_6/knowledge.md)
