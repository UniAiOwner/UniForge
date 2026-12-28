# 05 — Layout, Bento Grid Algebra & Spatial Spacing

**Category ID:** `05_layout_bento_and_spacing`  
**Sources:** `instavault_248_knowledge.json` + `captions_all_248.txt` + `UniUI 2.0`

## Summary
Spatial layout across mobile POS and enterprise dashboards is governed by a `4dp/8dp` mathematical grid, Bento spanning algebra (`S_k = k*u + (k-1)*g`), Miller's `4–9` modules viewport cap, Fitts's Law `2x1`/`2x2` hero sizing, Gestalt proximity (`>= 2x` unrelated gap), Anti-Starvation Row Budgeting, and Android IME/NavBar safe insets.

---

## Core Rules

1. **4dp / 8dp Mathematical Grid & Concentric Radii (`LAY-01`)**
   - All gutters, paddings, and heights snap to `4dp` micro-steps and `8dp` macro-rhythms.
   - Nested containers obey concentric corner math: `|R_outer - (R_inner + P)| <= 0.5dp` (`GATE-RADIUS-MATH`).
2. **Bento Grid Spanning Algebra (`LAY-02`)**
   - Multi-column spans must include internal gutters: `S_k = k * u + (k - 1) * g` (tolerance `<= 1.0dp`, `GATE-BENTO-SPAN`).
   - On compact mobile POS (`< 360dp`), card styles are restricted to `Simple`, `Outline`, `Accent`, `Split`, and `Dashed`.
3. **Miller's Law Viewport Module Cap (`LAY-03`)**
   - Keep each viewport to `4–9` distinct Bento modules (`7 +/- 2`) so operators never face working-memory overload.
4. **Fitts's Law `2x1` / `2x2` Hero Targets (`LAY-04`)**
   - Place high-frequency actions (`Scan IMEI`, `Cart`, `Review Bill`, `Confirm & Print`) in `2x1` or `2x2` hero cards inside the lower 50% thumb zone to maximize `W` and minimize `D`.
5. **Gestalt Proximity (`LAY-05`)**
   - Gaps between unrelated card clusters must be `>= 2x` the spacing between related elements inside a cluster (`G_unrelated >= 2 * G_related`).
6. **Anti-Starvation Row Budgeting (`LAY-06`)**
   - Every horizontal `Row` mixing dynamic text with badges, prices, or icons MUST give the flexible text `Modifier.weight(1f, fill = false)` with `maxLines = 1` and `TextOverflow.Ellipsis`.
7. **Android Dialog IME & NavBar Safe Insets (`LAY-07`)**
   - Reserve `96dp` bottom clearance in resting state (above system navigation bar) and `imeBottom + 16dp` when the soft keyboard is open (`B_clear = max(96dp, H_ime + 16dp)`).

---

## Formulas & Tokens

- **Bento Span:** `S_k = k * u + (k - 1) * g`
- **Concentric Radius:** `|R_outer - (R_inner + P)| <= 0.5dp`
- **Gestalt Proximity:** `G_unrelated >= 2 * G_related`
- **Safe Bottom Inset:** `B_clear = max(96dp, H_ime + 16dp)`

| Token | Value | Usage |
| :--- | :--- | :--- |
| `grid_micro_dp` / `grid_macro_dp` | `4dp` / `8dp` | Base spatial rhythm |
| `bento_gutter_standard_dp` | `12dp` | Default Bento grid gutter |
| `miller_modules_min` / `max` | `4` / `9` | Viewport card ceiling |
| `resting_bottom_clearance_dp` | `96dp` | NavBar + gesture pill clearance |
| `ime_clearance_buffer_dp` | `16dp` | Buffer above open soft keyboard |

---

## Strict Bans
- Viewports with `> 9` Bento modules.
- Spanning cards that omit `(k - 1) * g` gutter width.
- Horizontal `Row` layouts without `Modifier.weight(1f, fill = false)` on dynamic text (starves prices/badges).
- Nested rounded cards violating `R_outer = R_inner + P`.
- Bottom sheets/dialogs clipped by NavBar (`< 96dp`) or IME (`< ime + 16dp`).

---

## Verified Reference Images & Evidence
- `@ignat.designer` (Caption `[242]` & `[247]`): [007_ignat.designer_DhVVkxCiERk.jpg](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniInstaVault/downloads/UI_Designing/007_ignat.designer_DhVVkxCiERk.jpg), [002_ignat.designer_DhSSk3TCoYU.jpg](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniInstaVault/downloads/UI_Designing/002_ignat.designer_DhSSk3TCoYU.jpg) — Modular dashboard parts & Miller's cap prioritization.
- `@uiux.subash` (Caption `[219]` & `[145]`): [030_uiux.subash_DhNWZBiuAxq.jpg](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniInstaVault/downloads/UI_Designing/030_uiux.subash_DhNWZBiuAxq.jpg), [004_uiux.subash_DhC_rNftIgE.jpg](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniInstaVault/downloads/UI_Designing_Recent/004_uiux.subash_DhC_rNftIgE.jpg) — Card hierarchy, spacing & IA structure.
- `@uiuxcenter` (Caption `[140]`): [009_uiuxcenter_Dhc4O-liCh_.jpg](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniInstaVault/downloads/UI_Designing_Recent/009_uiuxcenter_Dhc4O-liCh_.jpg) — Finexy Bento grid layout.
- `@uiuxmanuel` (Caption `[092]`): [057_uiuxmanuel_DhJS3rnhj8L.jpg](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniInstaVault/downloads/UI_Designing_Recent/057_uiuxmanuel_DhJS3rnhj8L.jpg) — Concentric corner radius math.
- `@davidm_ai` (Caption `[236]`): [013_davidm_ai_Dg2fuYFg6xd.jpg](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniInstaVault/downloads/UI_Designing/013_davidm_ai_Dg2fuYFg6xd.jpg) — Responsive `2x1`/`2x2` Bento grid.
- `@asib469632` (Caption `[245]`): [004_asib469632_DhSthj3zn-3.jpg](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniInstaVault/downloads/UI_Designing/004_asib469632_DhSthj3zn-3.jpg) — Snap-to-grid Bento modules.

## Per-Image Knowledge Folders (`items/`)
- [002_not_one_flat_image_this_dashboard_is_49_real](items/002_not_one_flat_image_this_dashboard_is_49_real/knowledge.md)
- [004_let_every_teacher_build_their_own_dashboard](items/004_let_every_teacher_build_their_own_dashboard/knowledge.md)
- [004_i_often_see_designers_spend_a_lot_of_time_ch](items/004_i_often_see_designers_spend_a_lot_of_time_ch/knowledge.md)
- [007_1_284_signals_in_3_out](items/007_1_284_signals_in_3_out/knowledge.md)
- [009_finexy_finance_saas_dashboard_design](items/009_finexy_finance_saas_dashboard_design/knowledge.md)
- [013_responsive_bento_grid_for_agentic_ui](items/013_responsive_bento_grid_for_agentic_ui/knowledge.md)
- [030_i_always_tell_my_team_when_i_look_at_a_digit](items/030_i_always_tell_my_team_when_i_look_at_a_digit/knowledge.md)
- [057_follow_for_more_ui_design_tips](items/057_follow_for_more_ui_design_tips/knowledge.md)
